import json
from unittest.mock import patch

from tribunal import public_free
from tribunal.cli import main


SETTINGS = {
    "TRIBUNAL_PUBLIC_FREE_ENABLED": "true",
    "OPENROUTER_API_KEY": "fake-public-only",
    "TRIBUNAL_PUBLIC_SINGLE_MODEL": "vendor/selected:free",
    "TRIBUNAL_PUBLIC_REVIEWER_MODEL": "vendor/selected:free",
}


class DiagnosticConnection:
    requests = 0
    last_payload = None

    def __init__(self, host, timeout=None):
        self.host = host

    def request(self, method, path, body, headers):
        type(self).requests += 1
        self.payload = json.loads(body)
        type(self).last_payload = self.payload

    def getresponse(self):
        self.status = 200
        return self

    def getheader(self, name):
        return None

    def read(self, size):
        output = {
            "position": "NOT JUSTIFIED",
            "argument": [{"point": x, "facts": [f"F{i}"]} for i, x in enumerate(("A", "B", "C"), 1)],
            "strongest_against": {"statement": "A", "answer": "B"},
            "doubt": "none", "closing": "This is a concise closing statement.",
            "tone": "measured",
            "admissions": [{"id": key, "admission": key, "basis": "role_profile_instruction", "facts": []}
                           for key in ("unarmed", "deceived_trust", "no_public_process",
                                       "tyrion_influence", "possible_turmoil")],
            "open_questions": [{"name": name, "response": "unknown", "facts": ["F1"]}
                               for name in ("Urgency", "Necessity", "Authority", "Motive",
                                            "Proportion", "Responsibility")],
        }
        return json.dumps({
            "choices": [{
                "message": {"content": json.dumps(output)},
                "finish_reason": "stop",
            }],
            "model": self.payload["model"],
            "usage": {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5},
        }).encode()

    def close(self):
        pass


def _env(monkeypatch):
    for key, value in SETTINGS.items():
        monkeypatch.setenv(key, value)


def test_diagnose_requires_confirmation_before_configuration(monkeypatch, capsys):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert main(["diagnose"]) == 2
    assert "confirm-live" in capsys.readouterr().err


def test_connectivity_diagnostic_routes_once_and_returns_safe_json(monkeypatch, capsys):
    _env(monkeypatch)
    DiagnosticConnection.requests = 0
    with patch.object(public_free, "HTTPSConnection", DiagnosticConnection):
        assert main(["diagnose", "--mode", "connectivity", "--confirm-live"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert DiagnosticConnection.requests == 1
    assert payload["status"] == "ok"
    assert payload["json_valid"] is True
    assert payload["requested_model"] == SETTINGS["TRIBUNAL_PUBLIC_SINGLE_MODEL"]
    assert "fake-public-only" not in json.dumps(payload)


def test_advocate_diagnostic_uses_real_schema_and_one_request(monkeypatch, capsys):
    _env(monkeypatch)
    DiagnosticConnection.requests = 0
    with patch.object(public_free, "HTTPSConnection", DiagnosticConnection):
        assert main(["diagnose", "--mode", "advocate", "--confirm-live"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert DiagnosticConnection.requests == 1
    assert payload["json_valid"] is True
    assert payload["schema_valid"] is True


def test_prefixed_cli_controls_reach_serialized_payload(monkeypatch, capsys):
    _env(monkeypatch)
    DiagnosticConnection.requests = 0
    with patch.object(public_free, "HTTPSConnection", DiagnosticConnection):
        assert main(["diagnose", "--mode", "connectivity", "--confirm-live",
                     "--json-mode", "--reasoning", "off"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "ok"
    assert DiagnosticConnection.last_payload["response_format"] == {"type": "json_object"}
    assert DiagnosticConnection.last_payload["reasoning"] == {"enabled": False}


def test_streamlit_secret_flags_are_prefixed(monkeypatch):
    values = dict(SETTINGS, TRIBUNAL_PUBLIC_JSON_MODE="true",
                  TRIBUNAL_PUBLIC_REASONING_ENABLED="false")
    settings = public_free.Settings.load(values, env={}, version="single_llm")
    assert settings.json_mode is True
    assert settings.reasoning_enabled is False
