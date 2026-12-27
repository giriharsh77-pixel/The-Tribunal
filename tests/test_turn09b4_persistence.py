import hashlib
import io
import json
import zipfile

import pytest

from tribunal.imported_trials import validate_imported_bundle


def _bundle(status="completed", results=None, context_trial="trial-1", force_results=False):
    artifacts = {"context.json": {"trial_id": context_trial}}
    if status == "completed" or force_results:
        artifacts["results.json"] = results if results is not None else {"trial_id": "trial-1"}
        artifacts["report.md"] = "# report"
    raw = {name: (json.dumps(value, separators=(",", ":")) if isinstance(value, dict) else value)
           for name, value in artifacts.items()}
    checksums = {name: hashlib.sha256(value.encode()).hexdigest() for name, value in raw.items()}
    manifest = {"schema_version": 2, "trial_id": "trial-1", "status": status,
                "checksum_algorithm": "sha256", "artifact_checksums": checksums}
    raw["manifest.json"] = json.dumps(manifest, separators=(",", ":"))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, value in raw.items():
            archive.writestr(name, value)
    return out.getvalue()


def test_completed_and_failed_round_trip():
    assert validate_imported_bundle(_bundle())["results"]["trial_id"] == "trial-1"
    assert validate_imported_bundle(_bundle("failed"))["results"] is None


@pytest.mark.parametrize("manifest_change", [
    {"status": "unknown"},
    {"status": "failed"},
])
def test_status_and_failed_completed_results_rejected(manifest_change):
    data = _bundle(status=manifest_change["status"], force_results=True)
    with pytest.raises(ValueError):
        validate_imported_bundle(data.replace(b'"status":"completed"', json.dumps(manifest_change).encode()))


def test_missing_trial_identity_and_context_mismatch_rejected():
    with pytest.raises(ValueError):
        validate_imported_bundle(_bundle(results={}))
    with pytest.raises(ValueError):
        validate_imported_bundle(_bundle(context_trial="other"))


def test_null_results_rejected():
    with pytest.raises(ValueError):
        validate_imported_bundle(_bundle(results=None).replace(
            b'{"trial_id":"trial-1"}', b'null', 1))
