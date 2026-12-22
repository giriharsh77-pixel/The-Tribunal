"""Server-side allow-list and hardened read-only research artifact discovery.

The public app never accepts a free-form filesystem path. Discovery is limited to
explicitly approved research roots (the project's saved ``runs/`` directory and
validated approved recorded fixtures). Every candidate is contained under its
approved root, symlinks are never followed, file size and traversal depth are
bounded, and no absolute filesystem path is returned to presentation code.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAX_ARTIFACT_FILE_BYTES = 5_000_000
MAX_CONTEXT_MANIFEST_BYTES = 2_000_000
MAX_DISCOVERY_DEPTH = 4
MAX_DISCOVERY_ENTRIES = 2000
MAX_DISCOVERY_FILES = 400

_KINDS = (
    ("stability", "stability.json", "Stability"),
    ("order", "order_effect.json", "Order effect"),
    ("ablation", "ablation.json", "Prompt ablation"),
    ("persona", "persona_fidelity.json", "Persona fidelity"),
    ("facts", "fact_discipline.json", "Fact discipline"),
    ("performance", "metrics.json", "Performance"),
)
_FILENAME_TO_KIND = {filename: kind for kind, filename, _title in _KINDS}

# Explicit static allow-list. Add a directory here only after an exercise leader
# approves it as a read-only research source; never derive it from user input.
APPROVED_RESEARCH_DIRECTORIES = (
    {
        "id": "project_runs",
        "label": "Saved project research runs (approved read-only directory)",
        "path": PROJECT_ROOT / "runs",
        "scope": "approved_runs",
    },
)


def approved_sources() -> List[dict]:
    """Return only server-approved read-only research sources (never user paths)."""
    sources: List[dict] = []
    for item in APPROVED_RESEARCH_DIRECTORIES:
        path = Path(item["path"])
        try:
            if path.is_dir() and not path.is_symlink():
                sources.append({**item, "path": path})
        except OSError:
            continue
    try:
        from . import recorded
        sources.extend(recorded.approved_fixture_directories())
    except Exception:
        # Discovery must never make the page fail or expose paths on loader errors.
        pass
    return sources


def _empty_found() -> Dict[str, list]:
    return {kind: [] for kind, _filename, _title in _KINDS}


def _is_within(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def discover_artifacts(base_dir: Path) -> Dict[str, list]:
    """Read known saved artifacts read-only within an approved root.

    Rejects symlinked/traversal roots, skips symlinks, escapes, oversized files
    and over-deep nesting, enforces entry/file bounds and never emits absolute
    paths. Returns a mapping of kind -> list of artifact entries.
    """
    found = _empty_found()
    raw = Path(base_dir)
    if ".." in raw.parts:
        return found
    try:
        if raw.is_symlink() or not raw.is_dir():
            return found
        root = raw.resolve()
    except OSError:
        return found

    scanned_entries = 0
    processed_files = 0
    truncated = False

    def walk(directory: Path, rel_parts: tuple[str, ...], depth: int) -> None:
        nonlocal scanned_entries, processed_files, truncated
        if truncated or depth > MAX_DISCOVERY_DEPTH:
            return
        try:
            with os.scandir(directory) as it:
                children = sorted(list(it), key=lambda e: e.name)
        except OSError:
            return
        for child in children:
            if truncated:
                return
            scanned_entries += 1
            if scanned_entries > MAX_DISCOVERY_ENTRIES:
                truncated = True
                return
            try:
                if child.is_symlink():
                    continue
                path = Path(child.path)
                if not _is_within(root, path):
                    continue
                if child.is_dir(follow_symlinks=False):
                    if depth + 1 <= MAX_DISCOVERY_DEPTH:
                        walk(path, rel_parts + (child.name,), depth + 1)
                    continue
                if not child.is_file(follow_symlinks=False):
                    continue
            except OSError:
                continue
            if child.name not in _FILENAME_TO_KIND:
                continue
            if processed_files >= MAX_DISCOVERY_FILES:
                truncated = True
                return
            processed_files += 1
            kind = _FILENAME_TO_KIND[child.name]
            try:
                if path.stat().st_size > MAX_ARTIFACT_FILE_BYTES:
                    continue
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError, UnicodeDecodeError):
                continue
            if not isinstance(data, dict):
                continue
            rel_key = "/".join(rel_parts + (child.name,))
            run_name = rel_parts[0] if rel_parts else child.name
            entry = {
                "artifact_key": rel_key,
                "run_name": run_name,
                "data": data,
            }
            if kind == "performance":
                manifest_path = path.parent / "manifest.json"
                try:
                    if (not manifest_path.is_symlink()
                            and _is_within(root, manifest_path)
                            and manifest_path.is_file()
                            and manifest_path.stat().st_size <= MAX_CONTEXT_MANIFEST_BYTES):
                        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                        if isinstance(manifest, dict):
                            if isinstance(manifest.get("execution_mode"), str):
                                entry["context_mode"] = manifest["execution_mode"]
                            if isinstance(manifest.get("reviewed"), bool):
                                entry["context_reviewed"] = manifest["reviewed"]
                except (OSError, ValueError, UnicodeDecodeError):
                    pass
            found[kind].append(entry)

    walk(root, (), 0)
    for entries in found.values():
        entries.sort(key=lambda e: e["artifact_key"])
    return found
