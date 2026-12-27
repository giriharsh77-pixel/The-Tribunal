"""Bounded, read-only validation of user-provided audit bundles."""
from __future__ import annotations

import io
import json
import posixpath
import zipfile

from .audit_bundle import TOP_LEVEL_BUNDLE_FILES, verify_manifest

MAX_ZIP_BYTES = 25 * 1024 * 1024
MAX_ENTRY_BYTES = 5 * 1024 * 1024
MAX_ENTRIES = 128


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
    allowed = set(TOP_LEVEL_BUNDLE_FILES)
    for info in archive.infolist():
        name = info.filename
        if (name not in allowed or name.startswith("/") or "\\" in name
                or posixpath.normpath(name) != name or info.is_dir()
                or (info.external_attr >> 16) & 0o170000 == 0o120000
                or info.file_size > MAX_ENTRY_BYTES):
            raise ValueError("Audit bundle contains an unsafe or unsupported entry.")
    required = {"manifest.json", "context.json", "results.json"}
    if not required.issubset(names):
        raise ValueError("Audit bundle is missing required artifacts.")
    extracted = {}
    for name in names:
        extracted[name] = archive.read(name)
    try:
        manifest = json.loads(extracted["manifest.json"])
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Audit manifest is malformed.") from exc
    if not isinstance(manifest, dict) or manifest.get("schema_version") not in (1, 2):
        raise ValueError("Unsupported audit schema version.")
    # Verify checksums in memory without extracting user data.
    checksums = manifest.get("artifact_checksums", {})
    import hashlib
    for name, expected in checksums.items():
        if name not in extracted or hashlib.sha256(extracted[name]).hexdigest() != expected:
            raise ValueError("Audit bundle checksum verification failed.")
    try:
        results = json.loads(extracted["results.json"])
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Results artifact is malformed.") from exc
    if not isinstance(results, dict):
        raise ValueError("Results artifact is malformed.")
    trial_id = manifest.get("trial_id")
    if trial_id and results.get("trial_id") and trial_id != results["trial_id"]:
        raise ValueError("Audit bundle trial identities are inconsistent.")
    return {"origin": "user-imported", "trusted": False, "manifest": manifest,
            "results": results, "artifacts": extracted}
