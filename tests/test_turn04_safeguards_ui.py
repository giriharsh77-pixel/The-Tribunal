"""Turn 04 failing-first regression tests for safeguards and presentation helpers.

Written before the Turn 04 implementation. All tests are offline: mock clients,
in-memory schemas, or subprocess safety guards that cannot reach a provider.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from tribunal.facts import FACTS
from tribunal.llm import LLMError, MockClient
from tribunal.pipeline import PipelineError, run_case
from tribunal.safeguards import (
    DEFAULT_MAX_MODEL_CALLS,
    MAX_BOUNDED_RETRIES,
    MIN_STANDARD_MODEL_CALLS,
    CallBudget,
    CallLimitExceeded,
    ExecutionLimits,
    LiveExecutionNotConfirmed,
    assert_live_confirmation,
)


def test_standard_trial_minimum_and_bounded_limits(monkeypatch):
    assert MIN_STANDARD_MODEL_CALLS == 14
    assert DEFAULT_MAX_MODEL_CALLS >= MIN_STANDARD_MODEL_CALLS
    limits = ExecutionLimits()
    assert limits.max_retries <= MAX_BOUNDED_RETRIES
    assert limits.max_model_calls >= MIN_STANDARD_MODEL_CALLS
    assert limits.snapshot()["max_model_calls"] == limits.max_model_calls

    with pytest.raises(ValueError):
        ExecutionLimits(max_model_calls=0)
    with pytest.raises(ValueError):
        ExecutionLimits(max_retries=MAX_BOUNDED_RETRIES + 1)

    monkeypatch.setenv("TRIBUNAL_MAX_MODEL_CALLS", "21")
    monkeypatch.setenv("TRIBUNAL_MAX_RETRIES", "1")
    env_limits = ExecutionLimits.from_env()
    assert env_limits.max_model_calls == 21
    assert env_limits.max_retries == 1


def test_live_confirmation_is_explicit():
    with pytest.raises(LiveExecutionNotConfirmed):
        assert_live_confirmation(False)
    assert assert_live_confirmation(True) is True


def test_call_budget_enforces_server_side_limit():
    budget = CallBudget(3)
    assert budget.reserve() == 1
    assert budget.reserve() == 2
    assert budget.reserve() == 3
    assert budget.used == 3
    assert budget.remaining == 0
    with pytest.raises(CallLimitExceeded):
        budget.reserve()


def test_run_case_call_limit_persists_failed_audit_without_reports(tmp_path):
    with pytest.raises((PipelineError, LLMError)):
        run_case(
            MockClient(), MockClient(), tmp_path,
            limits=ExecutionLimits(max_model_calls=3, max_retries=0),
        )
    assert not (tmp_path / "results.json").exists()
    assert not (tmp_path / "report.md").exists()
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "failed"
    assert manifest["error_category"] == "call_limit_exceeded"
    log = [json.loads(line) for line in
           (tmp_path / "call_log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert any(rec.get("error_category") == "call_limit_exceeded" for rec in log)


def test_batch_script_requires_explicit_provider_selection():
    script = Path("scripts/run_all.sh")
    assert script.exists()
    env = {**os.environ, "EXTRA": "", "ALLOW_LIVE": ""}
    result = subprocess.run(
        ["bash", str(script)], env=env, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 2
    assert "explicit" in (result.stderr + result.stdout).lower()

    env = {**os.environ, "EXTRA": "--provider openai", "ALLOW_LIVE": ""}
    result = subprocess.run(
        ["bash", str(script)], env=env, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 2
    assert "allow_live" in (result.stderr + result.stdout).lower()

    env = {**os.environ, "EXTRA": "--provider openai", "ALLOW_LIVE": "1"}
    # Do not run the live batch. Inspect the script guard and require the operator to
    # have selected live intentionally; the actual live path is not exercised offline.
    assert "ALLOW_LIVE" in script.read_text(encoding="utf-8")


def test_evidence_lookup_resolves_only_agreed_facts():
    from tribunal.ui.arguments import evidence_fact

    assert evidence_fact("F2") == FACTS["F2"]
    assert evidence_fact("F99") is None
    assert evidence_fact(None) is None


def test_research_figures_handle_unavailable_and_legacy_data():
    from tribunal.ui.research import (
        ablation_figure,
        fact_discipline_figure,
        order_figure,
        performance_figure,
        persona_figure,
        stability_figure,
    )

    figures = [
        stability_figure({}),
        order_figure({}),
        ablation_figure({}),
        persona_figure({}),
        fact_discipline_figure({}),
        performance_figure({}),
    ]
    for fig in figures:
        assert fig is not None
        text = " ".join(str(a.text) for a in fig.layout.annotations)
        assert "unavailable" in text.lower() or "no compatible" in text.lower()

    legacy = {"schema_version": None, "per_judge": {}, "runs": 1}
    assert stability_figure(legacy) is not None


def test_artifact_labels_distinguish_live_mock_and_legacy():
    from tribunal.ui.research import artifact_label

    assert "legacy" in artifact_label({"schema_version": None}).lower()
    mock = artifact_label({"schema_version": 2, "execution_mode": "mock", "reviewed": False})
    assert "mock" in mock.lower() and "unreviewed" in mock.lower()
    live = artifact_label({"schema_version": 2, "execution_mode": "live", "reviewed": True})
    assert "live" in live.lower() and "reviewed" in live.lower()
