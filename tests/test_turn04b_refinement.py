"""Turn 04B failing-first tests: substantive curated demo, recorded replay and docs.

All tests are offline. No test reads `.env`, contacts a provider or mutates `runs/`.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from tribunal import facts, prompts
from tribunal.facts import FACTS, OPEN_QUESTIONS
from tribunal.llm import LLMError, MockClient
from tribunal.pipeline import run_case
from tribunal.profiles import ADVOCATES, JUDGES
from tribunal.validate import validate_advocate, validate_judge


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _combined_text(obj) -> str:
    return json.dumps(obj, ensure_ascii=False).lower()


ADVOCATE_ADMISSION_TERMS = {
    "jon": ["unarmed", "deceiv", "public process", "tyrion", "turmoil"],
    "tyrion": ["raise", "varys", "misjudg", "make up", "prediction", "certain"],
    "daenerys": ["surrender", "ordinary people", "speech", "more war", "fear", "oppos"],
    "grey_worm": ["atrocit", "prisoner", "grief", "loyal", "institution"],
}

JUDGE_VERDICT_SIDE = {
    "kant": "not justified",
    "mill": "justified",
    "arendt": "not justified",
}


def _sample_live_fixture_run(tmp_path: Path) -> Path:
    """Create a schema-v2 completed run marked with live provenance using offline code."""
    class RecordedLiveClient(MockClient):
        model = "recorded-fixture-model"
        execution_mode = "live"
        provider = "recorded-fixture-provider"

    run_dir = tmp_path / "source-run"
    run_case(RecordedLiveClient(), RecordedLiveClient(), run_dir, seed=0)
    return run_dir


def _write_index(root: Path, entries: list[dict]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "index.json").write_text(
        json.dumps({"schema_version": 2, "fixtures": entries}, indent=2),
        encoding="utf-8",
    )


def _install_fixture(root: Path, fixture_id: str, source_run: Path) -> dict:
    from tribunal.recorded import DEFAULT_FIXTURE_ROOT  # noqa: F401 - ensures module exists

    dest = root / fixture_id
    shutil.copytree(source_run, dest)
    manifest_bytes = (dest / "manifest.json").read_bytes()
    entry = {
        "id": fixture_id,
        "directory": fixture_id,
        "title": "Approved recorded trial",
        "approved_by": "Course exercise leader",
        "approved_at": "2026-12-22",
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "source_note": "Sanitized completed trial approved for replay.",
    }
    _write_index(root, [entry])
    return entry


# ---------------------------------------------------------------------------
# Task 1 - substantive curated offline demonstration
# ---------------------------------------------------------------------------

def test_curated_demo_is_separate_from_lightweight_mock():
    from tribunal.demo import CuratedDemoClient
    from tribunal import llm

    mock = MockClient()
    curated = CuratedDemoClient()
    assert mock.model == "mock"
    assert curated.model != mock.model
    assert not isinstance(curated, MockClient)
    assert curated.execution_mode == "mock"
    assert "curated" in curated.model or "synthetic" in curated.model
    assert isinstance(llm.make_client("mock"), CuratedDemoClient)
    # The lightweight mock remains usable directly for tests/plumbing.
    direct = json.loads(MockClient().complete("[ROLE:advocate:jon]", ""))
    assert "[mock" in direct["position"]


def test_curated_advocates_meet_every_required_output_and_admission():
    from tribunal.demo import CURATED_ADVOCATES

    assert set(CURATED_ADVOCATES) == set(ADVOCATES)
    for key, output in CURATED_ADVOCATES.items():
        errors, warnings = validate_advocate(output)
        assert errors == [], (key, errors)
        assert warnings == [], (key, warnings)
        profile = ADVOCATES[key]
        assert isinstance(output["position"], str) and output["position"].strip()
        low_pos = output["position"].lower()
        if profile["side"] == "Defense":
            assert "justified" in low_pos and "not justified" not in low_pos, key
        else:
            assert "not justified" in low_pos, key
        assert len(output["argument"]) == 3
        for idx, point in enumerate(output["argument"], 1):
            assert len(point["point"]) >= 40, (key, idx)
            assert point["facts"] and all(f in FACTS for f in point["facts"])
        assert len(output["strongest_against"]["statement"]) >= 30
        assert len(output["strongest_against"]["answer"]) >= 30
        assert len(output["doubt"]) >= 30
        assert len(output["closing"].split()) <= 120
        # Every mandatory admission is structured and present in the visible argument.
        admissions = output.get("admissions")
        assert isinstance(admissions, list) and len(admissions) >= 4, key
        combined = _combined_text(output)
        for term in ADVOCATE_ADMISSION_TERMS[key]:
            assert term in combined, (key, term)
        # All six open questions are explicitly addressed by each advocate.
        oq = output.get("open_questions")
        assert isinstance(oq, list)
        assert {item["name"] for item in oq} == set(OPEN_QUESTIONS), key
        for item in oq:
            assert len(item["response"]) >= 20
            assert item["facts"] and all(f in FACTS for f in item["facts"])
        # Tone/personality markers are present without prohibited tone claims.
        assert isinstance(output.get("tone"), str) and output["tone"].strip()


def test_curated_judges_apply_assigned_questions_limits_and_separate_verdicts():
    from tribunal.demo import CURATED_JUDGES

    assert set(CURATED_JUDGES) == set(JUDGES)
    verdicts = {}
    for key, output in CURATED_JUDGES.items():
        errors, warnings = validate_judge(output, key)
        assert errors == [], (key, errors)
        assert warnings == [], (key, warnings)
        verdict = output["verdict"]
        assert verdict in ("JUSTIFIED", "NOT JUSTIFIED")
        verdicts[key] = verdict
        assert len(output["main_principle"]) >= 30
        assert len(output["reasons"]) >= 3
        for reason in output["reasons"]:
            assert len(reason["reason"]) >= 40
            assert reason["facts"] and all(f in FACTS for f in reason["facts"])
        assert len(output["strongest_objection"]["objection"]) >= 30
        assert len(output["strongest_objection"]["answer"]) >= 30
        assert len(output["doubt"]) >= 30
        questions = output.get("questions")
        assert isinstance(questions, list) and len(questions) == 5, key
        assigned = JUDGES[key]["questions"]
        normalized = [" ".join(q["question"].split()) for q in questions]
        assert normalized == [" ".join(q.split()) for q in assigned], key
        for q in questions:
            assert len(q["answer"]) >= 25
            assert q["facts"] and all(f in FACTS for f in q["facts"])
        limits = output.get("limits_application")
        assert isinstance(limits, str) and len(limits) >= 30, key
        low = _combined_text(output)
        if key == "kant":
            assert "kant" in low and ("not claim" in low or "not kant" in low or "fictional" in low)
            assert "would have decided" not in low
        if key == "mill":
            assert any(w in low for w in ("likely", "unlikely"))
        if key == "arendt":
            assert "banality of evil" not in low
            assert "responsib" in low and "concrete" in low
        assert verdict.lower() == JUDGE_VERDICT_SIDE[key]
    # All three verdicts are kept separate; no merged/majority field exists.
    for output in CURATED_JUDGES.values():
        assert "overall_verdict" not in output and "majority_verdict" not in output


def test_curated_demo_covers_all_agreed_facts_and_runs_with_honest_provenance(tmp_path):
    from tribunal.demo import CURATED_ADVOCATES, CURATED_JUDGES, CuratedDemoClient
    from tribunal.llm import extract_json

    cited = set()
    for output in list(CURATED_ADVOCATES.values()) + list(CURATED_JUDGES.values()):
        for point in output.get("argument", []) + output.get("reasons", []):
            cited.update(point.get("facts", []))
        for question in output.get("questions", []) + output.get("open_questions", []):
            cited.update(question.get("facts", []))
        for admission in output.get("admissions", []):
            cited.update(admission.get("facts", []))
    assert cited == set(FACTS)

    result = run_case(CuratedDemoClient(), CuratedDemoClient(), tmp_path, seed=0)
    assert result["reviewed"] is True
    assert result["execution_mode"] == "mock"
    assert result["advocate_model"] != "mock"
    demo_meta = result.get("synthetic_demo")
    assert isinstance(demo_meta, dict)
    assert demo_meta.get("kind") == "curated_prewritten"
    assert "not live" in demo_meta.get("label", "").lower() or "prewritten" in demo_meta.get("label", "").lower()
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert manifest["execution_mode"] == "mock"
    assert manifest.get("synthetic_demo")
    assert metrics["tokens"]["available"] is False
    assert metrics["cost"]["available"] is False
    # Recorded call outputs are the prewritten curated drafts, not fabricated live data.
    first = json.loads((tmp_path / "advocates" / "jon.json").read_text(encoding="utf-8"))
    raw = first["attempts"][-1]["raw"]
    assert extract_json(raw)["position"] == CURATED_ADVOCATES["jon"]["position"]
    assert "output_tokens\": null" in json.dumps(metrics) or metrics["tokens"]["available"] is False


def test_curated_schema_fields_are_optional_but_validated_when_present():
    from tribunal.demo import CURATED_ADVOCATES, CURATED_JUDGES

    assert "admissions" in prompts.ADVOCATE_SCHEMA and "open_questions" in prompts.ADVOCATE_SCHEMA
    assert "questions" in prompts.JUDGE_SCHEMA and "limits_application" in prompts.JUDGE_SCHEMA
    # Legacy outputs without the optional Turn 04B fields still validate.
    legacy_adv = {k: v for k, v in CURATED_ADVOCATES["jon"].items()
                  if k not in ("admissions", "open_questions", "tone")}
    assert validate_advocate(legacy_adv)[0] == []
    legacy_judge = {k: v for k, v in CURATED_JUDGES["kant"].items()
                    if k not in ("questions", "limits_application")}
    assert validate_judge(legacy_judge, "kant")[0] == []
    # Malformed structured fields are rejected.
    bad_adv = json.loads(json.dumps(CURATED_ADVOCATES["jon"]))
    bad_adv["admissions"] = [{"admission": "", "facts": ["F1"]}]
    assert validate_advocate(bad_adv)[0]
    bad_adv = json.loads(json.dumps(CURATED_ADVOCATES["jon"]))
    bad_adv["open_questions"] = bad_adv["open_questions"][:-1]
    assert validate_advocate(bad_adv)[0]
    bad_judge = json.loads(json.dumps(CURATED_JUDGES["kant"]))
    bad_judge["questions"] = bad_judge["questions"][:-1]
    assert validate_judge(bad_judge, "kant")[0]
    bad_judge = json.loads(json.dumps(CURATED_JUDGES["mill"]))
    bad_judge["questions"][0]["question"] = "A made-up question?"
    assert validate_judge(bad_judge, "mill")[0]
    bad_judge = json.loads(json.dumps(CURATED_JUDGES["mill"]))
    bad_judge["limits_application"] = "   "
    assert validate_judge(bad_judge, "mill")[0]


# ---------------------------------------------------------------------------
# Task 2 - read-only approved recorded trial replay
# ---------------------------------------------------------------------------

def test_recorded_replay_loads_only_approved_completed_sanitized_fixture(tmp_path):
    from tribunal import recorded

    root = tmp_path / "fixtures"
    _install_fixture(root, "approved-run-1", _sample_live_fixture_run(tmp_path))

    # Unapproved directory and traversal/symlink entries are never loaded.
    unapproved = root / "unapproved-run"
    unapproved.mkdir()
    shutil.copy(tmp_path / "source-run" / "results.json", unapproved / "results.json")
    outside = tmp_path / "outside-run"
    shutil.copytree(tmp_path / "source-run", outside)
    try:
        (root / "linked-run").symlink_to(outside, target_is_directory=True)
    except OSError:
        pass
    index = json.loads((root / "index.json").read_text(encoding="utf-8"))
    manifest_hash = hashlib.sha256((root / "approved-run-1" / "manifest.json").read_bytes()).hexdigest()
    index["fixtures"].extend([
        {"id": "unapproved", "directory": "unapproved-run", "title": "Should not show",
         "approved_by": "x", "approved_at": "2026-12-22", "manifest_sha256": "0" * 64},
        {"id": "../outside", "directory": "../outside-run", "title": "Traversal",
         "approved_by": "x", "approved_at": "2026-12-22", "manifest_sha256": "0" * 64},
        {"id": "linked", "directory": "linked-run", "title": "Symlink",
         "approved_by": "x", "approved_at": "2026-12-22", "manifest_sha256": manifest_hash},
    ])
    (root / "index.json").write_text(json.dumps(index), encoding="utf-8")

    fixtures = recorded.load_approved_fixtures(root)
    assert len(fixtures) == 1
    view = fixtures[0]
    summary = view["summary"]
    assert summary["id"] == "approved-run-1"
    assert summary["title"] == "Approved recorded trial"
    assert summary["approved_by"] == "Course exercise leader"
    assert summary["execution_mode"] == "live"
    assert summary["reviewed"] is True
    assert summary["model"] == "recorded-fixture-model"
    assert set(view["results"]["judges"]) == {"kant", "mill", "arendt"}
    for record in view["results"]["judges"].values():
        assert record["output"]["verdict"] in ("JUSTIFIED", "NOT JUSTIFIED")
    assert view["evidence_trace"]["facts"]
    assert view["manifest"]["status"] == "completed"
    assert view["metrics"]["tokens"]["available"] is False
    # No absolute filesystem path is exposed by the view.
    serialized = json.dumps(view, ensure_ascii=False)
    assert str(tmp_path) not in serialized
    assert str(root) not in serialized

    # Tampering with a recorded artifact after approval invalidates the fixture.
    results_path = root / "approved-run-1" / "results.json"
    original = results_path.read_bytes()
    results_path.write_bytes(original.replace(b"recorded-fixture-model", b"tampered-model"))
    assert recorded.load_approved_fixtures(root) == []
    results_path.write_bytes(original)
    assert len(recorded.load_approved_fixtures(root)) == 1

    # Synthetic/mock fixtures and failed fixtures are never eligible as recorded live trials.
    mock_entry = _install_fixture(root, "mock-run", tmp_path / "source-run")
    mock_manifest_path = root / "mock-run" / "manifest.json"
    mock_manifest = json.loads(mock_manifest_path.read_text(encoding="utf-8"))
    mock_manifest["execution_mode"] = "mock"
    mock_manifest_path.write_text(json.dumps(mock_manifest), encoding="utf-8")
    mock_entry["manifest_sha256"] = hashlib.sha256(mock_manifest_path.read_bytes()).hexdigest()
    _write_index(root, [mock_entry])
    assert recorded.load_approved_fixtures(root) == []


def test_default_recorded_fixture_index_is_honest_and_empty():
    from tribunal import recorded

    index_path = recorded.DEFAULT_FIXTURE_ROOT / "index.json"
    assert index_path.exists()
    index = json.loads(index_path.read_text(encoding="utf-8"))
    assert index["schema_version"] == 2
    assert isinstance(index["fixtures"], list)
    readme = (recorded.DEFAULT_FIXTURE_ROOT / "README.md").read_text(encoding="utf-8").lower()
    for needle in ("approved", "sanitized", "manifest_sha256", "index.json", "live"):
        assert needle in readme, needle
    assert recorded.load_approved_fixtures() == []


# ---------------------------------------------------------------------------
# Task 8 - case pack compliance documentation
# ---------------------------------------------------------------------------

def test_case_pack_compliance_matrix_covers_every_asset_and_admission():
    root = Path(__file__).resolve().parents[1]
    path = root / "docs" / "case-pack-compliance.md"
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    low = text.lower()
    for asset in ("ASSET 01", "ASSET 02", "ASSET 03", "ASSET 04", "ASSET 05",
                  "ASSET 06", "ASSET 07", "ASSET 08"):
        assert asset.lower() in low, asset
    for name in ("Jon Snow", "Tyrion Lannister", "Daenerys Targaryen", "Grey Worm"):
        assert name.lower() in low, name
    for judge in ("Judge A", "Judge B", "Judge C"):
        assert judge.lower() in low, judge
    for heading in ("source page", "implementation", "verification", "status",
                    "remaining verification"):
        assert heading in low, heading
    for term in ("must admit", "must not", "open questions", "rules for using evidence",
                 "not allowed as evidence", "banality of evil", "prediction",
                 "counterfactual", "semantic", "live"):
        assert term in low, term
    # All 8 agreed facts and 6 open questions are traceable.
    for i in range(1, 9):
        assert f"F{i}" in text
    for name in OPEN_QUESTIONS:
        assert name in text
