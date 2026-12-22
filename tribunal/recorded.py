"""Read-only loader for approved, sanitized recorded-trial fixtures.

A fixture is eligible only when:

* it is listed in ``fixtures/recorded/index.json`` (schema-v2 approval index),
* its directory resolves inside the approved fixture root with no traversal or
  symlink component,
* its ``manifest.json`` SHA-256 matches the approval index,
* the manifest verifies the checksums of every recorded artifact,
* the recorded run completed, was reviewed, used schema-v2 and records
  ``execution_mode: "live"`` (synthetic/mock or failed runs are ineligible).

Loaded views never include server filesystem paths. No model call is made by
this module. Files are opened read-only and never modified.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, List, Optional

from .audit_bundle import verify_manifest
from .llm import sanitize_value

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE_ROOT = PROJECT_ROOT / "fixtures" / "recorded"
MAX_JSON_BYTES = 5_000_000
MAX_CALL_LOG_BYTES = 5_000_000
INDEX_SCHEMA_VERSION = 2
REQUIRED_ENTRY_FIELDS = (
    "id", "directory", "title", "approved_by", "approved_at", "manifest_sha256",
    "source_note",
)


def _safe_child(root: Path, relative: str) -> Optional[Path]:
    """Return a contained regular path or None on traversal/symlink/escape."""
    if not isinstance(relative, str) or not relative.strip():
        return None
    rel = Path(relative)
    if rel.is_absolute() or any(part in ("", ".", "..") for part in rel.parts):
        return None
    current = root
    for part in rel.parts:
        current = current / part
        try:
            if current.is_symlink():
                return None
        except OSError:
            return None
    try:
        resolved_root = root.resolve()
        resolved = current.resolve()
        resolved.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    return current


def _read_json(path: Path, limit: int = MAX_JSON_BYTES) -> Optional[Any]:
    try:
        if path.is_symlink() or not path.is_file():
            return None
        if path.stat().st_size > limit:
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def _safe_read_bytes(path: Path, limit: int = MAX_JSON_BYTES) -> Optional[bytes]:
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
            return None
        return path.read_bytes()
    except OSError:
        return None


def load_approved_fixtures(root: Optional[Path] = None, *, _with_paths: bool = False) -> List[dict]:
    """Load only approved, sanitized, completed live-schema-v2 fixtures."""
    base = Path(DEFAULT_FIXTURE_ROOT if root is None else root)
    if ".." in base.parts or base.is_symlink() or not base.is_dir():
        return []
    try:
        base = base.resolve()
    except OSError:
        return []
    index_path = _safe_child(base, "index.json")
    if index_path is None:
        return []
    index = _read_json(index_path)
    if not isinstance(index, dict) or index.get("schema_version") != INDEX_SCHEMA_VERSION:
        return []
    entries = index.get("fixtures")
    if not isinstance(entries, list):
        return []

    views: List[dict] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if any(not isinstance(entry.get(k), str) or not entry[k].strip()
               for k in REQUIRED_ENTRY_FIELDS):
            continue
        expected_manifest = entry["manifest_sha256"].strip().lower()
        if len(expected_manifest) != 64 or any(c not in "0123456789abcdef" for c in expected_manifest):
            continue
        directory_rel = entry["directory"].strip()
        fixture_dir = _safe_child(base, directory_rel)
        if fixture_dir is None or fixture_dir.is_symlink() or not fixture_dir.is_dir():
            continue
        manifest_path = _safe_child(fixture_dir, "manifest.json")
        if manifest_path is None:
            continue
        manifest_bytes = _safe_read_bytes(manifest_path)
        if manifest_bytes is None:
            continue
        if hashlib.sha256(manifest_bytes).hexdigest() != expected_manifest:
            continue
        try:
            manifest = json.loads(manifest_bytes.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(manifest, dict):
            continue
        if (manifest.get("schema_version") != INDEX_SCHEMA_VERSION
                or manifest.get("status") != "completed"
                or manifest.get("reviewed") is not True
                or manifest.get("execution_mode") != "live"):
            continue
        verification = verify_manifest(fixture_dir)
        if verification.get("ok") is not True:
            continue

        results_path = _safe_child(fixture_dir, "results.json")
        results = _read_json(results_path) if results_path is not None else None
        if not isinstance(results, dict):
            continue
        if (results.get("schema_version") != INDEX_SCHEMA_VERSION
                or results.get("reviewed") is not True
                or results.get("execution_mode") != "live"):
            continue
        judges = results.get("judges")
        advocates = results.get("advocates")
        if not isinstance(judges, dict) or not isinstance(advocates, dict):
            continue
        if not set(("kant", "mill", "arendt")).issubset(set(judges)):
            continue
        if not set(("jon", "tyrion", "daenerys", "grey_worm")).issubset(set(advocates)):
            continue
        verdicts = []
        for record in judges.values():
            if not isinstance(record, dict) or record.get("ok") is not True:
                break
            output = record.get("output") if isinstance(record.get("output"), dict) else {}
            if output.get("verdict") not in ("JUSTIFIED", "NOT JUSTIFIED"):
                break
            verdicts.append(output.get("verdict"))
        if len(verdicts) != len(judges) or len(verdicts) < 3:
            continue

        metrics = _read_json(_safe_child(fixture_dir, "metrics.json")) or {}
        trace = _read_json(_safe_child(fixture_dir, "evidence_trace.json")) or {}
        isolation = _read_json(_safe_child(fixture_dir, "isolation_report.json")) or {}
        call_log: List[dict] = []
        log_path = _safe_child(fixture_dir, "call_log.jsonl")
        if log_path is not None:
            raw_log = _safe_read_bytes(log_path, limit=MAX_CALL_LOG_BYTES)
            if raw_log is not None:
                for line in raw_log.decode("utf-8", "ignore").splitlines():
                    if not line.strip():
                        continue
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(record, dict):
                        call_log.append(sanitize_value(record))

        if not isinstance(metrics, dict) or not isinstance(trace, dict):
            continue
        if not isinstance(isolation, dict):
            isolation = {}

        summary = sanitize_value({
            "id": entry["id"],
            "title": entry["title"],
            "approved_by": entry["approved_by"],
            "approved_at": entry["approved_at"],
            "source_note": entry["source_note"],
            "execution_mode": manifest.get("execution_mode"),
            "reviewed": True,
            "status": manifest.get("status"),
            "schema_version": manifest.get("schema_version"),
            "trial_id": manifest.get("trial_id") or results.get("trial_id"),
            "run_id": results.get("run_id") or manifest.get("run_id"),
            "case_id": results.get("case_id") or manifest.get("case_id"),
            "model": results.get("judge_model") or "unavailable",
            "advocate_model": results.get("advocate_model") or "unavailable",
            "judge_model": results.get("judge_model") or "unavailable",
            "prompt_version": results.get("prompt_version") or manifest.get("prompt_version"),
            "timestamp": manifest.get("timestamp"),
            "manifest_sha256": expected_manifest,
        })
        view = sanitize_value({
            "summary": summary,
            "results": results,
            "manifest": manifest,
            "metrics": metrics,
            "evidence_trace": trace,
            "isolation_report": isolation,
            "call_log": call_log,
        })
        if _with_paths:
            views.append({"view": view, "path": fixture_dir})
        else:
            views.append(view)
    return views


def approved_fixture_directories(root: Optional[Path] = None) -> List[dict]:
    """Internal allow-list of validated fixture directories for research discovery.

    The returned ``path`` is consumed only by server-side discovery and is never
    rendered in the UI or serialized into views.
    """
    out = []
    for item in load_approved_fixtures(root, _with_paths=True):
        summary = item["view"]["summary"]
        out.append({
            "id": f"fixture:{summary['id']}",
            "title": summary["title"],
            "label": f"Approved recorded fixture · {summary['title']}",
            "path": item["path"],
            "scope": "approved_fixture",
        })
    return out


def fixture_root_label() -> str:
    """Safe display label; never expose a server filesystem path."""
    return "fixtures/recorded"
