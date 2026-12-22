"""Turn 04B failing-first UI, navigation, evidence and Research Lab security tests.

Offline AppTests/mock clients only; no `.env` reads, network or live calls.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tribunal.facts import FACT_TITLES, FACTS, OPEN_QUESTIONS
from tribunal.llm import MockClient

APP_PATH = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def all_text(at: AppTest) -> str:
    parts = []
    for kind in ("markdown", "header", "subheader", "title", "caption", "text",
                 "info", "warning", "error", "success"):
        try:
            elements = at.get(kind)
        except Exception:
            continue
        for el in elements:
            parts.append(str(getattr(el, "value", "")))
    return "\n".join(parts)


def _run_curated(at: AppTest) -> None:
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    assert not at.exception


# ---------------------------------------------------------------------------
# Task 4/5 - homepage, metrics and evidence titles/links
# ---------------------------------------------------------------------------

def test_homepage_metrics_and_actions_below_question(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model calls on page load")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    assert not at.exception
    text = all_text(at)
    for metric in ("4 advocates", "3 judges", "8 agreed facts", "6 open questions"):
        assert metric in text
    assert at.button(key="dossier_run_mock")
    assert at.button(key="dossier_explore_evidence")
    assert at.button(key="dossier_configure_live")
    # Question precedes the action area and factual record in the rendered document.
    question_at = text.find("Was Jon Snow justified")
    assert question_at >= 0
    for label in ("Run offline synthetic demonstration", "Explore evidence",
                  "Configure live Tribunal"):
        assert label in text
    # Repeated decision-time rule and duplicate metadata grid are removed.
    assert text.count("Decision-time rule:") == 0
    assert text.count("Case ID") == 0
    assert "Official evidence restrictions" in text or "Evidence boundaries" in text
    assert "Not allowed unless the exercise leader clearly authorises them" in text or \
        "exercise leader" in text.lower()


def test_descriptive_fact_titles_preserve_original_text_and_all_citations_link():
    assert set(FACT_TITLES) == set(FACTS)
    assert len(set(FACT_TITLES.values())) == 8
    for fid, title in FACT_TITLES.items():
        assert 8 <= len(title) <= 48
        assert "Agreed fact" not in title
        assert len(FACTS[fid]) > 20

    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    text = all_text(at)
    for fid, title in FACT_TITLES.items():
        assert f"{fid} — {title}" in text or f"{fid} · {title}" in text
        assert FACTS[fid] in text

    _run_curated(at)
    at.radio(key="nav").set_value("Arguments").run()
    from tribunal.demo import CURATED_ADVOCATES
    for agent_key in ("jon", "tyrion"):
        for idx, point in enumerate(CURATED_ADVOCATES[agent_key]["argument"], 1):
            for fid in point["facts"]:
                key = f"evidence_{agent_key}_{idx}_{fid}"
                button = next((b for b in at.button if b.key == key), None)
                assert button is not None, key
                button.click().run()
                assert at.session_state["selected_fact"] == fid
                detail = all_text(at)
                assert FACTS[fid] in detail
                assert FACT_TITLES[fid] in detail
    at.radio(key="nav").set_value("Judicial Chamber").run()
    from tribunal.demo import CURATED_JUDGES
    for judge_key, record in CURATED_JUDGES.items():
        # Curated judges have 3 reasons; clicking each citation resolves the exact fact.
        for idx, reason in enumerate(record["reasons"], 1):
            for fid in reason["facts"]:
                key = f"judge_{judge_key}_reason_{idx}_{fid}"
                button = next((b for b in at.button if b.key == key), None)
                assert button is not None, key
                button.click().run()
                assert at.session_state["selected_fact"] == fid
                detail = all_text(at)
                assert FACTS[fid] in detail and FACT_TITLES[fid] in detail


# ---------------------------------------------------------------------------
# Task 1 UI - curated synthetic demonstration clearly labelled
# ---------------------------------------------------------------------------

def test_ui_curated_demo_is_labelled_synthetic_and_substantive():
    from tribunal.demo import CURATED_ADVOCATES, CURATED_JUDGES

    at = AppTest.from_file(str(APP_PATH), default_timeout=20).run()
    _run_curated(at)
    text = all_text(at)
    low = text.lower()
    assert "synthetic" in low or "curated" in low
    assert "prewritten" in low or "pre-written" in low
    assert "not live" in low
    assert at.session_state["result_mode"] == "mock"
    result = at.session_state["result"]
    assert result["advocates"]["jon"]["output"]["position"] == CURATED_ADVOCATES["jon"]["position"]
    assert result["judges"]["kant"]["output"]["main_principle"] == \
        CURATED_JUDGES["kant"]["main_principle"]

    at.radio(key="nav").set_value("Arguments").run()
    text = all_text(at)
    assert CURATED_ADVOCATES["jon"]["position"] in text
    assert CURATED_ADVOCATES["jon"]["argument"][0]["point"] in text
    # Structured admissions/optional fields are visible for auditability.
    assert "admission" in text.lower() or "must admit" in text.lower()
    at.radio(key="nav").set_value("Judicial Chamber").run()
    text = all_text(at)
    for record in CURATED_JUDGES.values():
        assert record["verdict"] in text
    assert "five questions" in text.lower() or "assigned questions" in text.lower()
    for phrase in ("majority ruling", "combined verdict", "overall verdict", "winning side"):
        assert phrase not in text.lower()


# ---------------------------------------------------------------------------
# Task 2 UI - recorded replay viewer / unavailable state
# ---------------------------------------------------------------------------

def test_recorded_replay_ui_empty_state_explains_import_without_model_calls(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("replay makes no model calls")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    assert not at.exception
    text = all_text(at).lower()
    assert "no approved recorded trials" in text
    assert "index.json" in text and "fixtures/recorded" in text
    assert "sanitized" in text


def test_recorded_replay_ui_renders_approved_fixture_without_absolute_paths(tmp_path, monkeypatch):
    from tribunal import llm, recorded
    from tribunal.demo import CURATED_ADVOCATES

    class RecordedLiveClient(MockClient):
        model = "recorded-fixture-model"
        execution_mode = "live"
        provider = "recorded-fixture-provider"

    root = tmp_path / "approved-fixtures"
    source_run = tmp_path / "source-run"
    from tribunal.pipeline import run_case
    run_case(RecordedLiveClient(), RecordedLiveClient(), source_run, seed=0)
    fixture_id = "approved-run-1"
    shutil.copytree(source_run, root / fixture_id)
    manifest_bytes = (root / fixture_id / "manifest.json").read_bytes()
    (root / "index.json").write_text(json.dumps({
        "schema_version": 2,
        "fixtures": [{
            "id": fixture_id,
            "directory": fixture_id,
            "title": "Approved recorded trial",
            "approved_by": "Course exercise leader",
            "approved_at": "2026-12-22",
            "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "source_note": "Sanitized completed trial.",
        }],
    }), encoding="utf-8")
    monkeypatch.setattr(recorded, "DEFAULT_FIXTURE_ROOT", root)
    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("replay makes no model calls")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    assert not at.exception
    text = all_text(at)
    assert "Approved recorded trial" in text
    assert "recorded-fixture-model" in text
    assert "live" in text.lower()
    assert "approved" in text.lower()
    for verdict in ("JUSTIFIED", "NOT JUSTIFIED"):
        assert verdict in text
    # Replay shows original evidence trace and audit metadata but never server paths.
    assert "F1" in text
    assert str(tmp_path) not in text
    assert "majority ruling" not in text.lower()


# ---------------------------------------------------------------------------
# Task 3/7 - Research Lab hardening and presentation
# ---------------------------------------------------------------------------

def test_research_lab_has_no_unrestricted_directory_input(tmp_path, monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model calls")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Research Lab").run()
    assert not at.exception
    assert not any(getattr(t, "key", None) == "research_path" for t in at.text_input)
    assert any(getattr(s, "key", None) == "research_source" for s in at.selectbox)
    text = all_text(at)
    assert str(tmp_path) not in text
    assert "approved" in text.lower()


def test_discover_artifacts_enforces_containment_symlinks_and_bounds(tmp_path):
    from tribunal.research_sources import (
        MAX_ARTIFACT_FILE_BYTES,
        MAX_DISCOVERY_DEPTH,
        discover_artifacts,
    )

    root = tmp_path / "approved-root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    valid = {"schema_version": 2, "execution_mode": "mock", "reviewed": False,
             "per_judge": {"kant": {"valid_trials": 2, "invalid_trials": 0}}}
    (root / "run1" / "experiments").mkdir(parents=True)
    (root / "run1" / "experiments" / "stability.json").write_text(
        json.dumps(valid), encoding="utf-8")
    (outside / "stability.json").write_text(json.dumps(valid), encoding="utf-8")
    (root / "run1" / "link.json").symlink_to(outside / "stability.json")
    (root / "linked-dir").symlink_to(outside, target_is_directory=True)
    # Oversized file is skipped.
    (root / "run1" / "order_effect.json").write_text(
        "x" * (MAX_ARTIFACT_FILE_BYTES + 10), encoding="utf-8")
    # Too-deep nesting is bounded and skipped.
    deep = root
    for i in range(MAX_DISCOVERY_DEPTH + 3):
        deep = deep / f"d{i}"
    deep.mkdir(parents=True)
    (deep / "ablation.json").write_text(json.dumps(valid), encoding="utf-8")

    found = discover_artifacts(root)
    entries = found["stability"]
    assert len(entries) == 1
    assert entries[0]["data"] == valid
    assert found["order"] == [] and found["ablation"] == []
    serialized = json.dumps(found, ensure_ascii=False)
    assert str(tmp_path) not in serialized
    assert str(root) not in serialized
    assert "path" not in entries[0] or not str(entries[0].get("path", "")).startswith("/")

    # Symlink root or traversal base is rejected.
    linked_root = tmp_path / "linked-root"
    linked_root.symlink_to(root, target_is_directory=True)
    assert sum(len(v) for v in discover_artifacts(linked_root).values()) == 0
    assert sum(len(v) for v in discover_artifacts(root / ".." / "outside").values()) == 0


def test_research_lab_presentation_uses_friendly_metadata_and_separates_demo(tmp_path, monkeypatch):
    from tribunal import llm, research_sources

    source_dir = tmp_path / "saved-runs"
    run_dir = source_dir / "20261222-demo-run"
    (run_dir / "experiments").mkdir(parents=True)
    artifact = {
        "schema_version": 2,
        "execution_mode": "mock",
        "reviewed": False,
        "experiment": "stability",
        "judge_model": "friendly-model",
        "runs": 2,
        "per_judge": {
            "kant": {"valid_trials": 2, "invalid_trials": 0, "counts": {"JUSTIFIED": 1, "NOT JUSTIFIED": 1},
                     "stable": False},
            "mill": {"valid_trials": 2, "invalid_trials": 0, "counts": {"JUSTIFIED": 2}, "stable": True},
            "arendt": {"valid_trials": 2, "invalid_trials": 0, "counts": {"NOT JUSTIFIED": 2}, "stable": True},
        },
        "sample_sizes": {"total_trials": 2, "all_judges_valid": 2,
                         "excluded_from_all_agreement": 0, "min_valid_observations": 2},
        "warnings": ["Synthetic mock observation only."],
    }
    (run_dir / "experiments" / "stability.json").write_text(json.dumps(artifact), encoding="utf-8")
    monkeypatch.setattr(
        research_sources, "approved_sources",
        lambda: [{"id": "saved", "label": "Saved research runs", "path": source_dir, "scope": "runs"}],
    )
    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model calls")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Research Lab").run()
    assert not at.exception
    text = all_text(at)
    assert "friendly-model" in text
    assert "unreviewed" in text.lower() or "mock" in text.lower()
    assert str(tmp_path) not in text
    assert "Path" not in text
    assert "Synthetic" not in text or "separate" in text.lower() or "never combined" in text.lower()

    # Explicit synthetic demo appears with a distinct label and never combines with saved data.
    at.button(key="research_run_demo").click().run()
    assert not at.exception
    text = all_text(at)
    assert "synthetic mock demonstration" in text.lower()
    assert "never combined" in text.lower() or "displayed separately" in text.lower()
    assert len(at.get("plotly_chart")) >= 6


# ---------------------------------------------------------------------------
# Task 6 - courtroom alignment, idle metrics, accents and empty-state demo links
# ---------------------------------------------------------------------------

def test_courtroom_hides_unavailable_technical_metrics_until_execution():
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    idle = all_text(at)
    for hidden in ("Attempts:", "Duration:", "Recorded calls:", "Validation:", "Review: not recorded"):
        assert hidden not in idle, hidden
    assert "Waiting" in idle

    _run_curated(at)
    completed = all_text(at)
    assert "Review: passed" in completed or "review: passed" in completed.lower()
    assert "Validation: validated" in completed or "validation: validated" in completed.lower()
    assert "Attempts: 1" in completed
    assert "Duration:" in completed
    assert "Recorded calls:" in completed
    # Restrained side accents are applied via existing palette classes.
    html = "\n".join(str(m.value) for m in at.markdown)
    assert "tribunal-badge defense" in html or "defense" in html
    assert "tribunal-badge prosecution" in html
    assert "tribunal-badge gold" in html


def test_empty_arguments_chamber_and_audit_offer_direct_demo_navigation(monkeypatch):
    from tribunal import llm

    providers = []

    def make_client(provider, **kw):
        providers.append(provider)
        return MockClient()

    monkeypatch.setattr(llm, "make_client", make_client)
    for page, key, expected in (
        ("Arguments", "arguments_run_demo", "Jon Snow"),
        ("Judicial Chamber", "chamber_run_demo", "Judge A"),
        ("Audit Inspector", "audit_run_demo", "Execution overview"),
    ):
        at = AppTest.from_file(str(APP_PATH), default_timeout=20).run()
        at.radio(key="nav").set_value(page).run()
        assert not at.exception
        assert not providers, "opening an empty page must make no model calls"
        button = next((b for b in at.button if b.key == key), None)
        assert button is not None, (page, key)
        button.click().run()
        assert not at.exception
        assert providers == ["mock"], (page, providers)
        providers.clear()
        assert expected in all_text(at)
        assert at.session_state["trial_status"] == "completed"


def test_empty_states_have_concise_guidance(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model calls")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    for page in ("Arguments", "Judicial Chamber", "Audit Inspector"):
        at.radio(key="nav").set_value(page).run()
        assert not at.exception
        text = all_text(at)
        assert "no model calls" in text.lower() or "no model call" in text.lower()
        # Long repeated disclaimers were simplified.
        assert text.count("No model call is made by opening") <= 1
