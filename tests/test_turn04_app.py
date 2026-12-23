"""Turn 04 Streamlit AppTest regressions.

All executions use explicit mock or scripted clients. No test selects or clicks a
live execution path, and no network or `.env` contents are accessed.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tribunal.facts import FACTS
from tribunal.llm import LLMError, MockClient

APP_PATH = Path(__file__).resolve().parents[1] / "streamlit_app.py"

NAV_PAGES = [
    "Case Dossier",
    "Live Courtroom",
    "Arguments",
    "Judicial Chamber",
    "Research Lab",
    "Audit Inspector",
]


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


def test_app_starts_without_model_calls(monkeypatch):
    from tribunal import llm

    def fail(*args, **kwargs):
        raise AssertionError("model client must not be created on startup")

    monkeypatch.setattr(llm, "make_client", fail)
    at = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    assert not at.exception
    text = all_text(at)
    assert "THE TRIBUNAL" in text
    assert "Seven perspectives. One case. Three independent judgments." in text
    assert "TRB-JS-001" in text


@pytest.mark.parametrize("page", NAV_PAGES)
def test_every_navigation_section_renders(page, monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model calls on navigation")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    at.radio(key="nav").set_value(page).run()
    assert not at.exception
    assert at.radio(key="nav").value == page
    assert page.lower() in all_text(at).lower() or page.split()[0].lower() in all_text(at).lower()


def test_mock_execution_completes_and_state_persists_without_duplicate_runs(monkeypatch):
    from tribunal import llm

    clients = []

    def make_client(provider, **kw):
        assert provider == "mock"
        client = MockClient()
        clients.append(client)
        return client

    monkeypatch.setattr(llm, "make_client", make_client)
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    assert not at.exception
    assert at.session_state["trial_status"] == "completed"
    assert at.session_state["result_mode"] == "mock"
    result = at.session_state["result"]
    assert len(result["advocates"]) == 4
    assert len(result["judges"]) == 3
    assert len(clients) == 1
    trial_id = at.session_state["trial_id"]
    assert trial_id == result["trial_id"]
    audits = at.session_state["audit_artifacts"]
    assert "results.json" in audits and "manifest.json" in audits
    assert "call_log.jsonl" in audits and "context.json" in audits
    assert len(audits["call_log.jsonl"].splitlines()) == 14
    assert at.session_state["audit_bundle"]

    # Navigation and ordinary reruns must never re-execute the trial.
    at.radio(key="nav").set_value("Arguments").run()
    at.radio(key="nav").set_value("Judicial Chamber").run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.run()
    assert len(clients) == 1
    assert at.session_state["trial_id"] == trial_id
    assert at.session_state["audit_bundle"]


def test_live_execution_requires_explicit_confirmation(monkeypatch):
    from tribunal import llm

    monkeypatch.setenv("TRIBUNAL_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    monkeypatch.setenv("TRIBUNAL_LIVE_ENABLED", "true")
    monkeypatch.setenv("TRIBUNAL_OPERATOR_ID", "test")
    monkeypatch.setenv("TRIBUNAL_ALLOWED_OPERATORS", "test")
    def fail(*args, **kwargs):
        raise AssertionError("live provider must not be created without confirmation")

    monkeypatch.setattr(llm, "make_client", fail)
    at = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.radio(key="provider_choice").set_value("Live provider").run()
    live_button = at.button(key="run_live")
    assert live_button.proto.disabled is True
    assert at.session_state["live_confirmed"] is False
    at.checkbox(key="confirm_live").check().run()
    assert at.session_state["live_confirmed"] is True
    assert at.button(key="run_live").proto.disabled is False
    assert "result" not in at.session_state or at.session_state["result"] is None


def test_four_advocates_three_judges_and_no_merged_verdict(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: MockClient())
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()

    at.radio(key="nav").set_value("Arguments").run()
    text = all_text(at)
    for name in ("Jon Snow", "Tyrion Lannister", "Daenerys Targaryen", "Grey Worm"):
        assert name in text
    for field in ("Position", "Strongest opposing", "Doubt", "Closing"):
        assert field.lower() in text.lower()

    at.radio(key="nav").set_value("Judicial Chamber").run()
    text = all_text(at)
    for name in ("Judge A", "Judge B", "Judge C", "Duty and Right",
                 "Harm and Liberty", "Power and Responsibility"):
        assert name in text
    low = text.lower()
    for forbidden in ("majority ruling", "combined verdict", "overall verdict",
                      "winning side", "consensus recommendation", "overall guilt"):
        assert forbidden not in low
    assert "JUSTIFIED" in text


def test_evidence_reference_is_interactive_and_resolves_fact(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: MockClient())
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    at.radio(key="nav").set_value("Arguments").run()
    button = at.button(key="evidence_jon_1_F2")
    assert not button.proto.disabled
    button.click().run()
    assert at.session_state["selected_fact"] == "F2"
    text = all_text(at)
    assert FACTS["F2"] in text
    assert "semantic support" in text.lower()


def test_audit_downloads_survive_reruns_and_navigation(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: MockClient())
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    bundle = at.session_state["audit_bundle"]
    artifacts = dict(at.session_state["audit_artifacts"])
    trial_id = at.session_state["trial_id"]
    at.radio(key="nav").set_value("Research Lab").run()
    at.radio(key="nav").set_value("Audit Inspector").run()
    at.run()
    assert at.session_state["audit_bundle"] == bundle
    assert at.session_state["audit_artifacts"] == artifacts
    assert at.session_state["trial_id"] == trial_id
    assert not at.exception
    assert at.get("download_button")


class FailingJonClient(MockClient):
    model = "failing-jon-ui"

    def complete(self, system, user, temperature=None):
        if "You are Jon Snow" in system:
            raise LLMError(
                "provider failed Bearer sk-turn04-secret-123456 authorization: sk-turn04-key",
                category="provider_http_error",
            )
        return super().complete(system, user, temperature)


def test_failed_run_preserves_sanitized_failure_evidence(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: FailingJonClient())
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    assert not at.exception
    assert at.session_state["trial_status"] == "failed"
    assert at.session_state["result"] is None
    error = at.session_state["error"]
    assert error and "sk-turn04" not in error
    artifacts = at.session_state["audit_artifacts"]
    assert "manifest.json" in artifacts
    assert "context.json" in artifacts
    assert "call_log.jsonl" in artifacts
    assert "results.json" not in artifacts
    assert "report.md" not in artifacts
    assert at.session_state["audit_bundle"]
    assert "sk-turn04" not in json.dumps({k: v.decode("utf-8", "ignore")
                                         for k, v in artifacts.items()})


def test_new_trial_clears_session_state_without_model_calls(monkeypatch):
    from tribunal import llm

    calls = []

    def make_client(provider, **kw):
        calls.append(provider)
        return MockClient()

    monkeypatch.setattr(llm, "make_client", make_client)
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    assert len(calls) == 1
    at.button(key="new_trial_sidebar").click().run()
    assert not at.exception
    assert at.session_state["result"] is None
    assert at.session_state["trial_id"] is None
    assert at.session_state["audit_artifacts"] == {}
    assert len(calls) == 1


def test_research_and_audit_pages_render_without_runs(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model calls")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    at.radio(key="nav").set_value("Research Lab").run()
    assert not at.exception
    assert "research" in all_text(at).lower()
    at.radio(key="nav").set_value("Audit Inspector").run()
    assert not at.exception
    assert "audit" in all_text(at).lower()


def test_dossier_actions_navigate_without_model_calls(monkeypatch):
    from tribunal import llm

    def fail(*args, **kwargs):
        raise AssertionError("dossier actions other than explicit mock run must not call models")

    monkeypatch.setattr(llm, "make_client", fail)
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.button(key="dossier_explore_evidence").click().run()
    assert not at.exception
    assert at.session_state["nav"] == "Arguments"
    assert at.session_state["selected_fact"] == "F1"
    assert FACTS["F1"] in all_text(at)

    at.radio(key="nav").set_value("Case Dossier").run()
    at.button(key="dossier_configure_live").click().run()
    assert not at.exception
    assert at.session_state["nav"] == "Live Courtroom"
    assert at.session_state["provider_choice"] == "Live provider"
    assert at.session_state["live_confirmed"] is False
    assert at.button(key="run_live").proto.disabled is True


def test_new_trial_resets_live_confirmation_without_model_calls(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model calls")),
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.radio(key="provider_choice").set_value("Live provider").run()
    at.checkbox(key="confirm_live").check().run()
    assert at.session_state["live_confirmed"] is True
    at.button(key="new_trial_sidebar").click().run()
    assert not at.exception
    assert at.session_state["live_confirmed"] is False
    assert at.session_state["confirm_live"] is False
    assert at.button(key="run_live").proto.disabled is True


def test_research_lab_explicit_mock_demo_and_legacy_labels(tmp_path, monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("Research Lab uses explicit MockClient only")),
    )
    legacy_dir = tmp_path / "saved" / "20260101-legacy"
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "stability.json").write_text(json.dumps({"runs": 1}), encoding="utf-8")
    (legacy_dir / "metrics.json").write_text(json.dumps({
        "schema_version": 2, "total_duration_ms": 2.0, "per_agent": {},
    }), encoding="utf-8")
    (legacy_dir / "manifest.json").write_text(json.dumps({
        "schema_version": 2, "execution_mode": "mock", "reviewed": False,
    }), encoding="utf-8")

    from tribunal import research_sources

    source = tmp_path / "saved"
    monkeypatch.setattr(
        research_sources, "approved_sources",
        lambda: [{"id": "saved", "label": "Saved research runs", "path": source, "scope": "runs"}],
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=25).run()
    at.radio(key="nav").set_value("Research Lab").run()
    assert not at.exception
    assert at.selectbox(key="research_source").value == "saved"
    assert any("legacy" in str(w.value).lower() for w in at.warning)

    at.button(key="research_run_demo").click().run()
    assert not at.exception
    demo = at.session_state["research_demo"]
    assert isinstance(demo, dict)
    assert set(demo) == {"stability", "order", "ablation", "persona", "facts", "performance"}
    for kind, artifact in demo.items():
        assert artifact["schema_version"] == 2
        if kind != "performance":
            assert artifact["reviewed"] is False
    assert any("synthetic mock demonstration" in str(w.value).lower() for w in at.warning)
    assert len(at.get("plotly_chart")) >= 6
    text = all_text(at)
    assert "unreviewed" in text.lower()
    assert "not official merged rulings" in text.lower() or "not official" in text.lower()


def test_research_lab_empty_or_missing_directory_is_explicit(tmp_path, monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(
        llm, "make_client",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model calls")),
    )
    from tribunal import research_sources

    monkeypatch.setattr(
        research_sources, "approved_sources",
        lambda: [{"id": "missing", "label": "Missing research runs",
                  "path": tmp_path / "missing", "scope": "runs"}],
    )
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Research Lab").run()
    assert not at.exception
    text = all_text(at).lower()
    assert "directory not found" in text
    assert "no compatible research artifacts loaded" in text
    assert len(at.get("plotly_chart")) == 0


def test_audit_inspector_after_mock_run_exposes_context_log_and_downloads(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: MockClient())
    at = AppTest.from_file(str(APP_PATH), default_timeout=20).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    at.radio(key="nav").set_value("Audit Inspector").run()
    assert not at.exception
    labels = [tab.label for tab in at.tabs]
    assert labels == [
        "Execution overview", "Context inspector", "Call log", "Isolation checks",
        "Evidence explorer", "Validation & retries", "Manifest", "Download centre",
    ]
    # Sanitized prompts are rendered from the recorded context artifact.
    context = json.loads(at.session_state["audit_artifacts"]["context.json"].decode("utf-8"))
    jon_call = next(
        call for call in context["calls"]
        if call.get("agent") == "jon" and call.get("stage") == "advocate"
    )
    at.selectbox(key="audit_context_call").set_value(jon_call["call_id"]).run()
    assert not at.exception
    assert any("You are Jon Snow" in code.value for code in at.code)
    assert any("TRB-JS-001" in code.value for code in at.code)
    # All genuinely recorded deliverables are offered for download.
    keys = {button.key for button in at.get("download_button")}
    for expected in (
        "audit_download_zip", "audit_download_report_md", "audit_download_results_json",
        "audit_download_context_json", "audit_download_call_log_jsonl",
        "audit_download_evidence_trace_json", "audit_download_isolation_report_json",
        "audit_download_metrics_json", "audit_download_manifest_json",
    ):
        assert expected in keys
    assert len(at.session_state["audit_artifacts"]["call_log.jsonl"].splitlines()) == 14


def test_failed_run_audit_bundle_omits_completed_artifacts_and_secrets(monkeypatch):
    import io
    import zipfile

    from tribunal import llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: FailingJonClient())
    at = AppTest.from_file(str(APP_PATH), default_timeout=20).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    assert not at.exception
    bundle = at.session_state["audit_bundle"]
    assert isinstance(bundle, (bytes, bytearray)) and bundle
    with zipfile.ZipFile(io.BytesIO(bundle)) as zf:
        names = zf.namelist()
        assert "manifest.json" in names
        assert "context.json" in names
        assert "call_log.jsonl" in names
        assert "results.json" not in names
        assert "report.md" not in names
        for name in names:
            raw = zf.read(name).decode("utf-8", "ignore")
            assert "sk-turn04" not in raw
    at.radio(key="nav").set_value("Audit Inspector").run()
    assert not at.exception
    keys = {button.key for button in at.get("download_button")}
    assert "audit_download_manifest_json" in keys
    assert "audit_download_results_json" not in keys
    assert "audit_download_report_md" not in keys


class InjectedHTMLClient(MockClient):
    def complete(self, system: str, user: str, temperature=None) -> str:
        raw = super().complete(system, user, temperature)
        if "You are Jon Snow" in system:
            data = json.loads(raw)
            data["position"] = '<img src=x onerror=alert(1)> <b>unsafe</b>'
            return json.dumps(data)
        return raw


def test_model_text_is_escaped_in_ui(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: InjectedHTMLClient())
    at = AppTest.from_file(str(APP_PATH), default_timeout=20).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    at.radio(key="nav").set_value("Arguments").run()
    assert not at.exception
    text = all_text(at)
    assert '<img src=x onerror=alert(1)>' not in text
    assert '<b>unsafe</b>' not in text
    assert "&lt;img src=x onerror=alert(1)&gt;" in text
