import json
from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from tribunal.llm import MockClient


APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


@pytest.fixture(autouse=True)
def _reset_public_quota(monkeypatch):
    from tribunal import public_free
    monkeypatch.setattr(public_free, "quota", public_free.PublicQuota())
SETTINGS = {"TRIBUNAL_PUBLIC_FREE_ENABLED": "true", "OPENROUTER_API_KEY": "fake-public-only"}


@pytest.mark.parametrize("extra,ready", [
    ({}, True), ({"TRIBUNAL_PUBLIC_FREE_MODEL": "vendor/small:free"}, True),
    ({"TRIBUNAL_PUBLIC_FREE_MODEL": "vendor/paid"}, False),
    ({"TRIBUNAL_PUBLIC_FREE_ENABLED": "false"}, False),
    ({"TRIBUNAL_BASE_URL": "https://example.invalid"}, False),
    ({"OPENROUTER_API_KEY": "", "GEMINI_API_KEY": "fake-other"}, False),
    ({"TRIBUNAL_PUBLIC_MAX_CALLS": "13"}, False),
])
def test_public_readiness(extra, ready):
    from tribunal.public_free import readiness
    status, _ = readiness(SETTINGS | extra, confirmed=True, env={})
    assert (status == "Ready") == ready


def test_start_new_opens_configuration():
    at = AppTest.from_file(APP).run()
    at.button(key="new_trial_sidebar").click().run()
    assert at.session_state["nav"] == "Live Courtroom"
    assert at.session_state["trial_status"] == "idle"


def test_public_quota_shared_budget_lease_and_boundary(monkeypatch):
    from tribunal import public_free as free
    monkeypatch.setattr(free, "quota", free.PublicQuota())
    with pytest.raises(free.PublicError, match="Confirm"):
        with free.public_trial(SETTINGS, confirmed=False, cooldown_until=0):
            pytest.fail("unexpected authorization")
    with free.public_trial(SETTINGS, confirmed=True, cooldown_until=0) as client:
        assert free.readiness(SETTINGS, confirmed=True)[0] == "Trial already running"
        with pytest.raises(free.PublicError, match="active"):
            with free.public_trial(SETTINGS, confirmed=True, cooldown_until=0):
                pytest.fail("duplicate launch")
        client.model = "other/free:free"
        with pytest.raises(free.PublicError, match="Unapproved"):
            client.complete("s", "u")
        for _ in range(15):
            free.quota.reserve(client)
    assert free.readiness(SETTINGS, confirmed=True)[0] == "Quota exhausted"
    free.quota.requests.clear()
    with free.public_trial(SETTINGS | {"TRIBUNAL_PUBLIC_MAX_CALLS": "14"},
                           confirmed=True, cooldown_until=0) as client:
        for _ in range(14):
            free.quota.reserve(client)
        with pytest.raises(free.PublicError, match="budget exhausted"):
            free.quota.reserve(client)


def test_evidence_view_and_research_filter():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button(key="dossier_explore_evidence").click().run()
    at.selectbox(key="browser_fact").set_value("F6").run()
    from tribunal.facts import FACTS
    assert any(FACTS["F6"] in m.value for m in at.markdown)
    at.radio(key="nav").set_value("Research Lab").run()
    at.button(key="research_run_demo").click().run()
    at.selectbox(key="research_kind").set_value("ablation").run()
    assert any("ablation" in m.value.lower() for m in at.markdown)
    assert not any(m.value == "#### Order effect" for m in at.markdown)


@pytest.mark.parametrize("status", [200, 429])
def test_public_ui_http_and_bundle(monkeypatch, status):
    from tribunal import public_free
    from tribunal.ui import state
    monkeypatch.setattr(public_free, "quota", public_free.PublicQuota())
    settings = dict(
        SETTINGS,
        TRIBUNAL_PUBLIC_SINGLE_MODEL="vendor/selected:free",
        TRIBUNAL_PUBLIC_REVIEWER_MODEL="vendor/selected:free",
    )
    if status == 429:
        # Retry-After (120s) must exceed this test trial's deadline.
        settings["TRIBUNAL_PUBLIC_TRIAL_TIMEOUT_SECONDS"] = "90"
    monkeypatch.setattr(state, "server_secrets", lambda: settings)
    calls = []

    class Connection:
        def __init__(self, host, timeout):
            assert host == "openrouter.ai"

        def request(self, method, path, body, headers):
            assert method == "POST" and path == "/api/v1/chat/completions"
            assert headers["Authorization"] == "Bearer fake-public-only"
            payload = json.loads(body)
            assert payload["model"] == "vendor/selected:free"
            assert not {"models", "reasoning_effort"} & payload.keys()
            calls.append(payload)
            system, user = [m["content"] for m in payload["messages"]]
            self.content = MockClient().complete(system, user)

        def getresponse(self):
            self.status = status
            return self

        def getheader(self, name):
            return "120"

        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": self.content}}],
                               "model": "vendor/selected:free"}).encode()

        def close(self):
            pass

    with patch.object(public_free, "HTTPSConnection", Connection):
        at = AppTest.from_file(APP, default_timeout=30).run()
        at.button(key="submit_official_charge_sheet").click().run()
        at.radio(key="nav").set_value("Live Courtroom").run()
        at.radio(key="provider_choice").set_value("Public free-only live").run()
        assert at.button(key="run_free").disabled
        at.checkbox(key="confirm_free").check().run()
        at.button(key="run_free").click().run()
        assert not at.exception
        assert at.session_state["audit_bundle"]
        if status == 200:
            assert len(calls) == 14
            assert len(at.session_state["result"]["judges"]) == 3
            assert "vendor/selected" in at.session_state["audit_artifacts"]["call_log.jsonl"].decode()
        else:
            assert at.session_state["trial_status"] == "failed"
            assert "results.json" not in at.session_state["audit_artifacts"]
            assert at.get("download_button")
        assert at.button(key="run_free").disabled
        assert "fake-public-only" not in str(at.session_state["audit_artifacts"])


# ---------------------------------------------------------------------------
# Settings boundary rejections and outbound request restrictions
# ---------------------------------------------------------------------------

def _base_settings():
    return {"TRIBUNAL_PUBLIC_FREE_ENABLED": "true", "OPENROUTER_API_KEY": "fake-public-only"}


def test_public_settings_rejects_paid_model_and_endpoint_override():
    from tribunal.public_free import PublicError, Settings
    with pytest.raises(PublicError, match="openrouter/free"):
        Settings.load(_base_settings() | {"TRIBUNAL_PUBLIC_FREE_MODEL": "vendor/paid"})
    with pytest.raises(PublicError, match="endpoint"):
        Settings.load(_base_settings() | {"TRIBUNAL_BASE_URL": "https://evil.example/v1"})
    with pytest.raises(PublicError, match="MAX_CALLS"):
        Settings.load(_base_settings() | {"TRIBUNAL_PUBLIC_MAX_CALLS": "13"})
    with pytest.raises(PublicError, match="COOLDOWN_SECONDS"):
        Settings.load(_base_settings() | {"TRIBUNAL_PUBLIC_COOLDOWN_SECONDS": "0"})


class FakeHTTPResponse:
    def __init__(self, status=200, payload=None, headers=None):
        self.status = status
        self.payload = payload
        self.headers = headers or {}

    def getheader(self, name):
        return self.headers.get(name)

    def read(self, size):
        if self.payload is None:
            return b""
        return json.dumps(self.payload).encode()


class FakeHTTPConnection:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def request(self, method, path, body, headers):
        self.requests.append((method, path, json.loads(body), headers))

    def getresponse(self):
        return self.response

    def close(self):
        pass


def _install_connection(monkeypatch, response):
    from tribunal import public_free
    holder = {}

    class Factory:
        def __call__(self, host, timeout):
            assert host == "openrouter.ai"
            holder["conn"] = FakeHTTPConnection(response)
            return holder["conn"]

    monkeypatch.setattr(public_free, "HTTPSConnection", Factory())
    return holder


def test_public_client_request_is_free_only(monkeypatch):
    from tribunal import public_free
    response = FakeHTTPResponse(payload={"choices": [{"message": {"content": "ok"}}], "model": "vendor/router-selected"})
    holder = _install_connection(monkeypatch, response)
    with public_free.public_trial(_base_settings() | {"GEMINI_API_KEY": "fake-gemini"},
                                  confirmed=True, cooldown_until=0) as client:
        content = client.complete("system text", "user text")
    assert content == "ok"
    method, path, payload, headers = holder["conn"].requests[0]
    assert method == "POST" and path == "/api/v1/chat/completions"
    assert headers["Authorization"] == "Bearer fake-public-only"
    assert payload["model"] == "openrouter/free"
    assert "models" not in payload and "reasoning_effort" not in payload
    assert payload["provider"]["allow_fallbacks"] is False
    assert payload["provider"]["max_price"] == {"prompt": 0, "completion": 0, "request": 0}
    assert [m["content"] for m in payload["messages"]] == ["system text", "user text"]
    # Router-selected model is recorded, not substituted for the requested model.
    assert client.model_selection == "free_router"


def test_public_client_redacts_key_and_invalid_model(monkeypatch):
    from tribunal import public_free
    payload = {"choices": [{"message": {"content": "leaked fake-public-only token"}}], "model": "bad model!!"}
    _install_connection(monkeypatch, FakeHTTPResponse(payload=payload))
    with public_free.public_trial(_base_settings(), confirmed=True, cooldown_until=0) as client:
        content = client.complete("s", "u")
    assert "fake-public-only" not in content
    assert content == "leaked [REDACTED] token"


def test_public_client_429_backs_off_and_fails(monkeypatch):
    from tribunal import public_free
    response = FakeHTTPResponse(status=429, headers={"Retry-After": "120"})
    _install_connection(monkeypatch, response)
    with public_free.public_trial(_base_settings(), confirmed=True, cooldown_until=0) as client:
        with pytest.raises(public_free.PublicError) as exc:
            client.complete("s", "u")
    assert exc.value.readiness == "Quota exhausted"
    assert public_free.quota.blocked_until > 0


def test_public_client_rejects_malformed_json_and_empty_completion(monkeypatch):
    from tribunal import public_free
    class RawResponse(FakeHTTPResponse):
        def read(self, size):
            return b"{not json"
    _install_connection(monkeypatch, RawResponse(payload=None))
    with public_free.public_trial(_base_settings(), confirmed=True, cooldown_until=0) as client:
        with pytest.raises(public_free.PublicError):
            client.complete("s", "u")
    _install_connection(monkeypatch, FakeHTTPResponse(payload={"choices": [{"message": {"content": "   "}}]}))
    with public_free.public_trial(_base_settings(), confirmed=True, cooldown_until=0) as client:
        with pytest.raises(public_free.PublicError):
            client.complete("s", "u")


def test_public_client_budget_boundary():
    from tribunal import public_free
    with public_free.public_trial(_base_settings() | {"TRIBUNAL_PUBLIC_MAX_CALLS": "14"},
                                  confirmed=True, cooldown_until=0) as client:
        for _ in range(14):
            public_free.quota.reserve(client)
        with pytest.raises(public_free.PublicError, match="budget exhausted"):
            public_free.quota.reserve(client)
