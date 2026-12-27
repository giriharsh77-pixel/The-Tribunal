import json

import pytest

from tribunal import public_free


def _settings(extra=None):
    values = {
        "TRIBUNAL_PUBLIC_FREE_ENABLED": "true",
        "OPENROUTER_API_KEY": "fake",
        "TRIBUNAL_PUBLIC_FREE_MODEL": "openrouter/free",
        "TRIBUNAL_PUBLIC_SINGLE_MODEL": "vendor/one:free",
        "TRIBUNAL_PUBLIC_REVIEWER_MODEL": "vendor/reviewer:free",
        "TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS": '{"recursive/flint-v1.1:free": 16384}',
    }
    values.update(extra or {})
    return public_free.Settings.load(values, env={}, version="single_llm")


def test_model_budget_validation_and_effective_flint_budget():
    cfg = _settings()
    assert cfg.model_max_tokens["recursive/flint-v1.1:free"] == 16384
    with pytest.raises(public_free.PublicError):
        _settings({"TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS": '{"vendor/one:free": true}'})
    with pytest.raises(public_free.PublicError):
        _settings({"TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS": '{"vendor/one:free": 16385}'})
    with pytest.raises(public_free.PublicError):
        _settings({"TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS":
                   '{"vendor/one:free": 1, "vendor/one:free": 2}'})
    with pytest.raises(public_free.PublicError):
        _settings({"TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS": '["vendor/one:free", 4096]'})


def test_configured_budget_is_serialized_and_exhaustion_metadata_is_pre_escalation(monkeypatch):
    cfg = _settings({"TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS": '{"recursive/flint-v1.1:free": 16384}'})
    trial = public_free.PublicTrial(cfg)
    client = public_free.PublicClient(cfg, trial=trial, model="recursive/flint-v1.1:free")
    quota = public_free.PublicQuota()
    monkeypatch.setattr(public_free, "quota", quota)
    quota.active = trial
    payloads = []
    class Response:
        status = 200
        def getheader(self, name): return None
        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": '{"partial": true}'},
                                           "finish_reason": "length"}]}).encode()
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, method, path, body, headers): payloads.append(json.loads(body))
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr(public_free, "HTTPSConnection", Connection)
    with pytest.raises(public_free.PublicError) as exc:
        client.complete("s", "u")
    assert payloads[0]["max_tokens"] == 8192
    assert exc.value.diagnostics["effective_token_budget"] == 8192
    assert exc.value.diagnostics["next_token_budget"] == 16384
    assert exc.value.diagnostics["recovery_scheduled"] is True


def test_non_flint_ceiling_is_used_in_payload(monkeypatch):
    cfg = _settings({"TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS": '{"vendor/one:free": 4096}'})
    trial = public_free.PublicTrial(cfg)
    client = public_free.PublicClient(cfg, trial=trial, model="vendor/one:free")
    quota = public_free.PublicQuota()
    monkeypatch.setattr(public_free, "quota", quota)
    quota.active = trial
    payloads = []
    class Response:
        status = 200
        def getheader(self, name): return None
        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": "{}"}}],
                               "model": "vendor/one:free"}).encode()
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, method, path, body, headers): payloads.append(json.loads(body))
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr(public_free, "HTTPSConnection", Connection)
    client.complete("s", "u")
    assert payloads[0]["max_tokens"] == 4096


def test_429_is_retryable_once_and_backoff_is_shared(monkeypatch):
    cfg = _settings()
    trial = public_free.PublicTrial(cfg)
    client = public_free.PublicClient(cfg, trial=trial, model="recursive/flint-v1.1:free")
    quota = public_free.PublicQuota()
    monkeypatch.setattr(public_free, "quota", quota)
    quota.active = trial
    monkeypatch.setattr(quota, "backoff", lambda header: None)
    original_reserve = quota.reserve
    monkeypatch.setattr(
        quota, "reserve",
        lambda current: original_reserve(current, clock=lambda: trial.started_at,
                                         wait=lambda seconds: None),
    )
    class Response:
        status = 429
        def getheader(self, name):
            return None
        def read(self, size):
            return b""
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, *args, **kwargs): pass
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr(public_free, "HTTPSConnection", Connection)
    with pytest.raises(public_free.PublicError) as first:
        client.complete("s", "u")
    assert first.value.retryable is True
    with pytest.raises(public_free.PublicError) as second:
        client.complete("s", "u")
    assert second.value.retryable is False
    assert trial.used == 2


def test_token_exhaustion_increases_budget_once(monkeypatch):
    cfg = _settings()
    trial = public_free.PublicTrial(cfg)
    client = public_free.PublicClient(cfg, trial=trial, model="recursive/flint-v1.1:free")
    quota = public_free.PublicQuota()
    monkeypatch.setattr(public_free, "quota", quota)
    quota.active = trial
    payloads = []
    class Response:
        status = 200
        def getheader(self, name): return None
        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": ""},
                                           "finish_reason": "length"}]}).encode()
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, method, path, body, headers):
            payloads.append(json.loads(body))
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr(public_free, "HTTPSConnection", Connection)
    with pytest.raises(public_free.PublicError) as exc:
        client.complete("s", "u")
    assert exc.value.retryable is True
    assert payloads[0]["max_tokens"] == 8192
    with pytest.raises(public_free.PublicError):
        client.complete("s", "u")
    assert payloads[1]["max_tokens"] == 16384
    assert "reasoning" not in payloads[0]
