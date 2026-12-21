"""Manifest integrity, checksums and safe audit-archive helpers."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Dict, List, Optional

from .llm import sanitize_value
from .provenance import SCHEMA_VERSION, utc_timestamp

TOP_LEVEL_BUNDLE_FILES = (
    "call_log.jsonl",
    "context.json",
    "isolation_report.json",
    "evidence_trace.json",
    "metrics.json",
    "results.json",
    "report.md",
    "manifest.json",
)
_ROLE_DIRS = ("advocates", "judges", "calibration")


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def sha256_json(obj) -> str:
    return sha256_text(canonical_json(obj))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_file(run_root: Path, path: Path) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    try:
        resolved = path.resolve()
        root = run_root.resolve()
        resolved.relative_to(root)
    except (OSError, ValueError):
        return False
    return True


def collect_bundle_files(run_dir: Path) -> List[str]:
    """Whitelisted, symlink-safe relative POSIX paths for audit artifacts."""
    root = Path(run_dir)
    if not root.is_dir():
        return []
    found: List[str] = []
    for name in TOP_LEVEL_BUNDLE_FILES:
        path = root / name
        if _safe_file(root, path):
            found.append(name)
    for dirname in _ROLE_DIRS:
        directory = root / dirname
        if not directory.is_dir() or directory.is_symlink():
            continue
        try:
            entries = sorted(directory.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for path in entries:
            if path.suffix.lower() not in (".json", ".md", ".jsonl"):
                continue
            if _safe_file(root, path):
                found.append(f"{dirname}/{path.name}")
    return sorted(dict.fromkeys(found))


def artifact_checksums(run_dir: Path) -> Dict[str, str]:
    root = Path(run_dir)
    checksums = {}
    for rel in collect_bundle_files(root):
        if rel == "manifest.json":
            continue
        path = root / rel
        if _safe_file(root, path):
            checksums[rel] = sha256_file(path)
    return checksums


def write_manifest(run_dir: Path, fields: dict) -> dict:
    """Write manifest.json last with checksums for all other whitelisted artifacts."""
    root = Path(run_dir)
    root.mkdir(parents=True, exist_ok=True)
    manifest = sanitize_value(dict(fields))
    manifest.setdefault("schema_version", SCHEMA_VERSION)
    manifest.setdefault("trial_id", None)
    manifest["written_at"] = utc_timestamp()
    manifest["artifact_checksums"] = artifact_checksums(root)
    manifest["checksum_algorithm"] = "sha256"
    manifest["checksum_note"] = (
        "Checksums cover the listed artifacts and exclude manifest.json itself to avoid a "
        "circular hash. They establish artifact integrity, not semantic truth or deterministic "
        "live model generation."
    )
    (root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest


def verify_manifest(run_dir: Path) -> dict:
    """Recompute checksums for files recorded in manifest.json."""
    root = Path(run_dir)
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        return {
            "ok": False,
            "manifest_found": False,
            "checked": 0,
            "missing": [],
            "modified": [],
            "error": "manifest.json is missing or not a regular file (legacy artifact or incomplete audit).",
        }
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "manifest_found": True,
            "checked": 0,
            "missing": [],
            "modified": [],
            "error": f"manifest.json could not be parsed: {type(exc).__name__}",
        }
    checksums = manifest.get("artifact_checksums") if isinstance(manifest, dict) else None
    if not isinstance(checksums, dict):
        return {
            "ok": False,
            "manifest_found": True,
            "checked": 0,
            "missing": [],
            "modified": [],
            "error": "manifest.json has no artifact_checksums mapping.",
        }
    missing: List[str] = []
    modified: List[str] = []
    unsafe: List[str] = []
    checked = 0
    for rel, expected in sorted(checksums.items()):
        if (not isinstance(rel, str) or rel.startswith("/") or "\\" in rel
                or any(part in ("", ".", "..") for part in rel.split("/"))):
            unsafe.append(str(rel))
            continue
        path = root / rel
        if not _safe_file(root, path):
            missing.append(rel)
            continue
        checked += 1
        actual = sha256_file(path)
        if not isinstance(expected, str) or actual != expected:
            modified.append(rel)
    ok = not missing and not modified and not unsafe
    out = {
        "ok": ok,
        "manifest_found": True,
        "checked": checked,
        "missing": sorted(missing),
        "modified": sorted(modified),
        "unsafe_paths": sorted(unsafe),
        "trial_id": manifest.get("trial_id"),
        "status": manifest.get("status"),
        "schema_version": manifest.get("schema_version"),
    }
    if not ok:
        out["error"] = "Artifact integrity verification failed."
    return out


def build_audit_bundle(run_dir: Path) -> bytes:
    """Build a zip archive containing only whitelisted audit artifacts."""
    root = Path(run_dir)
    files = collect_bundle_files(root)
    if not files:
        raise ValueError(f"No audit artifacts found in {root}")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            path = root / rel
            if not _safe_file(root, path):
                continue
            # Normalize and re-check archive names defensively.
            parts = [p for p in Path(rel).parts if p not in ("", ".", "..")]
            if not parts or any(p.startswith("/") for p in parts):
                continue
            arcname = "/".join(parts)
            zf.writestr(arcname, path.read_bytes())
    return buffer.getvalue()


def export_audit_bundle(run_dir: Path, out_path: Path) -> Path:
    """Write a safe audit ZIP to an explicit destination path."""
    data = build_audit_bundle(run_dir)
    dest = Path(out_path)
    if dest.suffix.lower() != ".zip":
        dest = dest.with_name(dest.name + ".zip")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest
