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

    def __init__(self, host, timeout=None):
        self.host = host

    def request(self, method, path, body, headers):
        type(self).requests += 1
        self.payload = json.loads(body)

    def getresponse(self):
        self.status = 200
        return self

    def getheader(self, name):
        return None

    def read(self, size):
        return json.dumps({
            "choices": [{
                "message": {"content": '{"position":"NOT JUSTIFIED","argument":[{"point":"A","facts":["F1"]},{"point":"B","facts":["F2"]},{"point":"C","facts":["F3"]}],"strongest_against":{"statement":"A","answer":"B"},"doubt":"none","closing":"This is a concise closing statement."}'},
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
