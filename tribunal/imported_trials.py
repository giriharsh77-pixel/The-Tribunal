"""Bounded, read-only validation of user-provided audit bundles."""
from __future__ import annotations

import io
import json
import posixpath
import zipfile

from .audit_bundle import TOP_LEVEL_BUNDLE_FILES, _ROLE_DIRS

MAX_ZIP_BYTES = 25 * 1024 * 1024
MAX_ENTRY_BYTES = 5 * 1024 * 1024
MAX_ENTRIES = 128
MAX_TOTAL_BYTES = 20 * 1024 * 1024


def validate_imported_bundle(data: bytes) -> dict:
    if not isinstance(data, (bytes, bytearray)) or len(data) > MAX_ZIP_BYTES:
        raise ValueError("Audit bundle exceeds the supported size limit.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("Audit bundle is not a valid ZIP archive.") from exc
    names = [info.filename for info in archive.infolist()]
    if len(names) > MAX_ENTRIES or len(names) != len(set(names)):
        raise ValueError("Audit bundle contains too many or duplicate entries.")
    if sum(info.file_size for info in archive.infolist()) > MAX_TOTAL_BYTES:
        raise ValueError("Audit bundle has excessive uncompressed size.")
    allowed = set(TOP_LEVEL_BUNDLE_FILES)
    for info in archive.infolist():
        name = info.filename
        parts = name.split("/")
        nested = len(parts) == 2 and parts[0] in _ROLE_DIRS and parts[1].endswith((".json", ".md", ".jsonl"))
        if (name not in allowed and not nested or name.startswith("/") or "\\" in name
                or posixpath.normpath(name) != name or info.is_dir()
                or (info.external_attr >> 16) & 0o170000 == 0o120000
                or info.file_size > MAX_ENTRY_BYTES):
            raise ValueError("Audit bundle contains an unsafe or unsupported entry.")
    required = {"manifest.json", "context.json"}
    if not required.issubset(names):
        raise ValueError("Audit bundle is missing required artifacts.")
    extracted = {}
    for name in names:
        extracted[name] = archive.read(name)
    def parse_json(raw):
        def hook(pairs):
            out = {}
            for key, value in pairs:
                if key in out:
                    raise ValueError("Duplicate JSON key.")
                out[key] = value
            return out
        return json.loads(raw, object_pairs_hook=hook)
    try:
        manifest = parse_json(extracted["manifest.json"])
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Audit manifest is malformed.") from exc
    try:
        context = parse_json(extracted["context.json"])
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError("Audit context is malformed.") from exc
    if not isinstance(context, dict):
        raise ValueError("Audit context must be an object.")
    if not isinstance(manifest, dict):
        raise ValueError("Audit manifest must be an object.")
    if context.get("trial_id") != manifest.get("trial_id"):
        raise ValueError("Audit context trial identity is inconsistent.")
    if (not isinstance(manifest, dict)
            or isinstance(manifest.get("schema_version"), bool)
            or manifest.get("schema_version") not in (1, 2)
            or not isinstance(manifest.get("trial_id"), str)
            or not manifest.get("trial_id").strip()
            or not isinstance(manifest.get("status"), str)
            or manifest.get("status") not in ("completed", "failed")
            or manifest.get("checksum_algorithm") != "sha256"):
        raise ValueError("Unsupported audit schema version.")
    # Verify checksums in memory without extracting user data.
    checksums = manifest.get("artifact_checksums")
    if not isinstance(checksums, dict) or not checksums:
        raise ValueError("Audit bundle has no checksum mapping.")
    import hashlib
    applicable = set(names) - {"manifest.json"}
    if set(checksums) != applicable:
        raise ValueError("Audit checksum coverage does not match bundle artifacts.")
    for name, expected in checksums.items():
        if name not in extracted or hashlib.sha256(extracted[name]).hexdigest() != expected:
            raise ValueError("Audit bundle checksum verification failed.")
    try:
        if "results.json" not in extracted:
            if manifest.get("status") != "failed":
                raise ValueError("Completed audit bundle is missing results.json.")
            results = None
        else:
            results = parse_json(extracted["results.json"])
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Results artifact is malformed.") from exc
    if results is not None and not isinstance(results, dict):
        raise ValueError("Results artifact is malformed.")
    status = manifest.get("status")
    if status == "completed":
        if results is None or not results.get("trial_id") or "report.md" not in extracted:
            raise ValueError("Completed audit bundle is incomplete.")
    elif results is not None or "report.md" in extracted:
        raise ValueError("Failed audit bundle contains completed artifacts.")
    trial_id = manifest.get("trial_id")
    if results is not None and results.get("trial_id") and trial_id != results["trial_id"]:
        raise ValueError("Audit bundle trial identities are inconsistent.")
    return {"origin": "user-imported", "trusted": False, "manifest": manifest,
            "results": results, "artifacts": extracted}
