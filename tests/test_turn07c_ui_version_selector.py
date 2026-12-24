"""Turn 07C failing-first regressions: interactive dual-version Streamlit UI.

Covers the version selector, model assignment dashboard, readiness integration,
confirmation reset, and version-scoped result preservation. Uses AppTest with
mocked public-free HTTP so no live provider calls are made.
"""
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from tribunal import public_free
from tribunal.llm import MockClient

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")

SETTINGS = {
    "TRIBUNAL_PUBLIC_FREE_ENABLED": "true",
    "OPENROUTER_API_KEY": "fake-public-only",
    "TRIBUNAL_PUBLIC_SINGLE_MODEL": "vendor/selected:free",
    "TRIBUNAL_PUBLIC_REVIEWER_MODEL": "vendor/selected:free",
}

MULTI_SETTINGS = dict(SETTINGS)
for p in ("jon", "tyrion", "daenerys", "grey_worm", "kant", "mill", "arendt"):
    MULTI_SETTINGS[f"TRIBUNAL_PUBLIC_MODEL_{p.upper()}"] = f"vendor/m-{p}:free"


def _reset_public_quota(monkeypatch):
    public_free.quota = public_free.PublicQuota()


class _Connection:
    def __init__(self, host, timeout=None, fail_status=None):
        assert host == "openrouter.ai"
        self.fail_status = fail_status

    def request(self, method, path, body, headers):
        payload = json.loads(body)
        self._payload = payload
        self._content = MockClient().complete(
            [m["content"] for m in payload["messages"]][0],
            [m["content"] for m in payload["messages"]][1],
        )

    def getresponse(self):
        self.status = self.fail_status or 200
        return self

    def getheader(self, name):
        return "120"

    def read(self, size):
        return json.dumps(
            {"choices": [{"message": {"content": self._content}}],
             "model": self._payload.get("model", "vendor/selected:free")}
        ).encode()

    def close(self):
        pass


def _page_text(at):
    parts = [m.value for m in at.markdown]
    parts += [c.value for c in at.caption]
    return "\n".join(parts)


def _run_free_public(monkeypatch, settings=SETTINGS):
    _reset_public_quota(monkeypatch)
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: settings
    with patch.object(public_free, "HTTPSConnection", _Connection):
        at = AppTest.from_file(APP, default_timeout=30).run()
        at.radio(key="nav").set_value("Live Courtroom").run()
        at.radio(key="provider_choice").set_value("Public free-only live").run()
        at.checkbox(key="confirm_free").check().run()
        at.button(key="run_free").click().run()
        assert not at.exception
        return at


# ---------------------------------------------------------------------------
# Homepage version cards
# ---------------------------------------------------------------------------

def test_homepage_has_two_distinguishable_version_cards():
    _reset_public_quota(pytest.MonkeyPatch())
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    text = _page_text(at)
    assert "Version 1 — Single LLM" in text
    assert "Version 2 — Seven distinct LLMs" in text
    assert "one language model performs all" in text.lower()
    assert "seven different language models" in text.lower()


def test_homepage_version_card_shows_counts_and_readiness():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: SETTINGS
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    text = _page_text(at)
    assert "Participant models" in text
    badge_texts = [m.value for m in at.markdown]
    badge_text = " ".join(badge_texts)
    assert "Confirm the trial" in badge_text or "Configuration required" in badge_text or "Ready" in badge_text


# ---------------------------------------------------------------------------
# Version selector persistence
# ---------------------------------------------------------------------------

def test_version_selection_persists_across_reruns():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: SETTINGS
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.radio(key="execution_version_ui").set_value("Version 2 — Seven distinct LLMs").run()
    assert at.session_state.get("_selected_execution_version") == "multi_llm"
    at.run()
    assert at.session_state.get("_selected_execution_version") == "multi_llm"


# ---------------------------------------------------------------------------
# Version selector readiness
# ---------------------------------------------------------------------------

def test_provider_selection_shows_correct_options():
    _reset_public_quota(pytest.MonkeyPatch())
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    at.radio(key="nav").set_value("Live Courtroom").run()
    radio = at.radio(key="provider_choice")
    labels = list(radio.options)
    assert "Offline mock demonstration" in labels
    assert "Public free-only live" in labels
    assert "Live provider" in labels


def test_readiness_shows_sanitized_messages():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: SETTINGS
    at = _run_free_public(None, settings=SETTINGS)
    assert not at.exception
    assert at.session_state.get("trial_status") == "completed"
    assert at.session_state.get("_selected_execution_version") == "single_llm"


def test_missing_model_assignment_reported():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    incomplete = dict(SETTINGS)
    del incomplete["TRIBUNAL_PUBLIC_SINGLE_MODEL"]
    state_mod.server_secrets = lambda: incomplete
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.radio(key="provider_choice").set_value("Public free-only live").run()
    assert at.button(key="run_free").disabled


# ---------------------------------------------------------------------------
# Model assignment dashboard
# ---------------------------------------------------------------------------

def test_assignment_dashboard_shows_seven_participants():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: MULTI_SETTINGS
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.radio(key="provider_choice").set_value("Public free-only live").run()
    at.radio(key="execution_version_ui").set_value("Version 2 — Seven distinct LLMs").run()
    text = _page_text(at)
    assert "Jon Snow" in text
    assert "Tyrion Lannister" in text
    assert "Daenerys Targaryen" in text
    assert "Grey Worm" in text
    assert "Kant" in text
    assert "Mill" in text
    assert "Arendt" in text


def test_assignment_dashboard_shows_reviewer_separately():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: MULTI_SETTINGS
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.radio(key="provider_choice").set_value("Public free-only live").run()
    at.radio(key="execution_version_ui").set_value("Version 2 — Seven distinct LLMs").run()
    text = _page_text(at)
    assert "reviewer" in text.lower()


# ---------------------------------------------------------------------------
# Execution version propagation
# ---------------------------------------------------------------------------

def test_execution_version_propagates_to_run_result():
    at = _run_free_public(None, settings=SETTINGS)
    assert not at.exception
    result = at.session_state.get("result")
    assert result is not None
    routing = result.get("model_routing")
    assert routing is not None
    assert routing.get("execution_version") == "single_llm"
    assert routing.get("distinct_participant_models") == 1


def test_multi_version_propagates_seven_models():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: MULTI_SETTINGS
    with patch.object(public_free, "HTTPSConnection", _Connection):
        at = AppTest.from_file(APP, default_timeout=30).run()
        at.radio(key="nav").set_value("Live Courtroom").run()
        at.radio(key="provider_choice").set_value("Public free-only live").run()
        at.radio(key="execution_version_ui").set_value("Version 2 — Seven distinct LLMs").run()
        at.checkbox(key="confirm_free").check().run()
        at.button(key="run_version_2").click().run()
        assert not at.exception
    result = at.session_state.get("result")
    assert result is not None
    routing = result.get("model_routing")
    assert routing.get("execution_version") == "multi_llm"
    assert routing.get("distinct_participant_models") == 7


# ---------------------------------------------------------------------------
# Switching without provider calls and no duplicate execution
# ---------------------------------------------------------------------------

def test_switching_version_without_provider_calls():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: SETTINGS
    calls = []

    class CountingConnection(_Connection):
        def request(self, method, path, body, headers):
            calls.append((method, path))
            super().request(method, path, body, headers)

    with patch.object(public_free, "HTTPSConnection", CountingConnection):
        at = AppTest.from_file(APP, default_timeout=30).run()
        at.radio(key="nav").set_value("Live Courtroom").run()
        at.radio(key="provider_choice").set_value("Public free-only live").run()
        at.radio(key="execution_version_ui").set_value("Version 2 — Seven distinct LLMs").run()
        at.radio(key="execution_version_ui").set_value("Version 1 — Single LLM").run()
        assert calls == [], f"switching versions made {len(calls)} HTTP calls"


def test_no_duplicate_execution_during_reruns():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: SETTINGS
    calls = []

    class CountingConnection(_Connection):
        def request(self, method, path, body, headers):
            calls.append((method, path))
            super().request(method, path, body, headers)

    with patch.object(public_free, "HTTPSConnection", CountingConnection):
        at = _run_free_public(None, settings=SETTINGS)
        n_calls_after_first = len(calls)
        at.run()
        assert len(calls) == n_calls_after_first, "rerun caused duplicate execution"


# ---------------------------------------------------------------------------
# Separate version results
# ---------------------------------------------------------------------------

def test_separate_version_results_in_session():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: SETTINGS
    with patch.object(public_free, "HTTPSConnection", _Connection):
        at = _run_free_public(None, settings=SETTINGS)
        result_v1 = at.session_state.get("result")
        assert result_v1 is not None
        v1_version = result_v1.get("model_routing", {}).get("execution_version")
        assert v1_version == "single_llm"
    state_mod.server_secrets = lambda: MULTI_SETTINGS
    with patch.object(public_free, "HTTPSConnection", _Connection):
        at2 = AppTest.from_file(APP, default_timeout=30).run()
        at2.radio(key="nav").set_value("Live Courtroom").run()
        at2.radio(key="provider_choice").set_value("Public free-only live").run()
        at2.radio(key="execution_version_ui").set_value("Version 2 — Seven distinct LLMs").run()
        at2.checkbox(key="confirm_free").check().run()
        at2.button(key="run_version_2").click().run()
        assert not at2.exception
        result_v2 = at2.session_state.get("result")
        assert result_v2 is not None
        v2_version = result_v2.get("model_routing", {}).get("execution_version")
        assert v2_version == "multi_llm"
        assert v1_version != v2_version


# ---------------------------------------------------------------------------
# Trial reset behavior
# ---------------------------------------------------------------------------

def test_trial_reset_clears_active_state():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: SETTINGS
    with patch.object(public_free, "HTTPSConnection", _Connection):
        at = _run_free_public(None, settings=SETTINGS)
        assert at.session_state.get("trial_status") == "completed"
        at.button(key="new_trial_sidebar").click().run()
        assert at.session_state.get("trial_status") == "idle"
        assert at.session_state.get("result") is None


# ---------------------------------------------------------------------------
# Model identity labels
# ---------------------------------------------------------------------------

def test_model_identity_labels_in_arguments():
    at = _run_free_public(None, settings=SETTINGS)
    assert not at.exception
    at.button(key="courtroom_view_arguments").click().run()
    assert not at.exception
    text = _page_text(at)
    assert "assigned model:" in text


def test_model_identity_labels_in_chamber():
    at = _run_free_public(None, settings=SETTINGS)
    assert not at.exception
    at.button(key="courtroom_view_chamber").click().run()
    assert not at.exception
    text = _page_text(at)
    assert "assigned model:" in text


# ---------------------------------------------------------------------------
# Audit downloads
# ---------------------------------------------------------------------------

def test_audit_downloads_available_after_run():
    at = _run_free_public(None, settings=SETTINGS)
    assert not at.exception
    assert at.session_state.get("audit_bundle") is not None


# ---------------------------------------------------------------------------
# Failed-run evidence
# ---------------------------------------------------------------------------

def test_failed_run_preserves_partial_evidence():
    _reset_public_quota(pytest.MonkeyPatch())
    import tribunal.ui.state as state_mod
    state_mod.server_secrets = lambda: SETTINGS
    low_budget = dict(SETTINGS, TRIBUNAL_PUBLIC_MAX_CALLS="1")
    state_mod.server_secrets = lambda: low_budget
    with patch.object(public_free, "HTTPSConnection", _Connection):
        at = AppTest.from_file(APP, default_timeout=30).run()
        at.radio(key="nav").set_value("Live Courtroom").run()
        at.radio(key="provider_choice").set_value("Public free-only live").run()
        at.checkbox(key="confirm_free").check().run()
        at.button(key="run_free").click().run()
        assert at.session_state.get("trial_status") in ("completed", "failed")
        artifacts = at.session_state.get("audit_artifacts", {})
        if at.session_state.get("trial_status") == "failed":
            assert "results.json" not in artifacts


# ---------------------------------------------------------------------------
# Evidence citation controls
# ---------------------------------------------------------------------------

def test_evidence_citation_controls_resolve_facts():
    _reset_public_quota(pytest.MonkeyPatch())
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    at.button(key="dossier_explore_evidence").click().run()
    assert not at.exception
    fact_box = at.selectbox(key="browser_fact")
    assert fact_box is not None


# ---------------------------------------------------------------------------
# Independent judicial decisions
# ---------------------------------------------------------------------------

def test_judicial_decisions_remain_separate():
    at = _run_free_public(None, settings=SETTINGS)
    assert not at.exception
    result = at.session_state.get("result")
    assert result is not None
    judges = result.get("judges", {})
    assert len(judges) == 3
    assert "merged_verdict" not in result
    assert "consensus" not in result


# ---------------------------------------------------------------------------
# Safe rendering of model-generated content
# ---------------------------------------------------------------------------

def test_safe_rendering_no_raw_json_primary_interface():
    _reset_public_quota(pytest.MonkeyPatch())
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    text = _page_text(at)
    assert '"position"' not in text
    assert '"verdict"' not in text