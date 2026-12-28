import json

import pytest

from tribunal import public_free


def _multi(hybrid=False, kant="vendor/kant:free"):
    values = {
        "TRIBUNAL_PUBLIC_FREE_ENABLED": "true",
        "OPENROUTER_API_KEY": "fake",
        "TRIBUNAL_PUBLIC_REVIEWER_MODEL": "vendor/reviewer:free",
        "TRIBUNAL_PUBLIC_MODEL_JON": "vendor/jon:free",
        "TRIBUNAL_PUBLIC_MODEL_TYRION": "vendor/tyrion:free",
        "TRIBUNAL_PUBLIC_MODEL_DAENERYS": "vendor/daenerys:free",
        "TRIBUNAL_PUBLIC_MODEL_GREY_WORM": "vendor/grey:free",
        "TRIBUNAL_PUBLIC_MODEL_KANT": kant,
        "TRIBUNAL_PUBLIC_MODEL_MILL": "vendor/mill:free",
        "TRIBUNAL_PUBLIC_MODEL_ARENDT": "vendor/arendt:free",
    }
    if hybrid:
        values.update({
            "TRIBUNAL_PUBLIC_HYBRID_ENABLED": "true",
            "TRIBUNAL_PUBLIC_PAID_MODEL": public_free.PAID_KANT_MODEL,
            "TRIBUNAL_PUBLIC_ALLOW_IN_MEMORY_PAID_BUDGET": "true",
            "TRIBUNAL_PUBLIC_MODEL_MILL": public_free.PAID_MODELS["mill"],
            "TRIBUNAL_PUBLIC_MODEL_ARENDT": public_free.PAID_MODELS["arendt"],
            "TRIBUNAL_PUBLIC_PAID_MODEL_MILL": public_free.PAID_MODELS["mill"],
            "TRIBUNAL_PUBLIC_PAID_MODEL_ARENDT": public_free.PAID_MODELS["arendt"],
        })
    return values


def test_hybrid_disabled_rejects_paid_kant_and_enabled_allows_only_kant():
    with pytest.raises(public_free.PublicError):
        public_free.Settings.load(_multi(kant=public_free.PAID_KANT_MODEL),
                                  env={}, version="multi_llm")
    cfg = public_free.Settings.load(_multi(True, public_free.PAID_KANT_MODEL),
                                    env={}, version="multi_llm")
    assert cfg.models["kant"] == public_free.PAID_KANT_MODEL
    with pytest.raises(public_free.PublicError):
        public_free.Settings.load(_multi(True, "openai/gpt-4o"),
                                  env={}, version="multi_llm")


def test_version_one_remains_free_with_same_hybrid_server_settings():
    values = _multi(True, public_free.PAID_KANT_MODEL)
    values["TRIBUNAL_PUBLIC_SINGLE_MODEL"] = "vendor/single:free"
    cfg = public_free.Settings.load(values, env={}, version="single_llm")
    assert cfg.hybrid_enabled is True
    assert all(model == "vendor/single:free" for model in cfg.models.values())


def test_paid_payload_has_limits_and_no_reasoning(monkeypatch):
    cfg = public_free.Settings.load(_multi(True, public_free.PAID_KANT_MODEL),
                                    env={}, version="multi_llm")
    trial = public_free.PublicTrial(cfg)
    client = public_free.PublicClient(cfg, trial=trial, model=public_free.PAID_KANT_MODEL,
                                      participant="kant")
    quota = public_free.PublicQuota()
    monkeypatch.setattr(public_free, "quota", quota)
    quota.active = trial
    monkeypatch.setattr(public_free, "hybrid_budget", public_free.HybridBudget())
    payloads = []

    class Response:
        status = 200
        def getheader(self, name): return None
        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": "{}"}}],
                               "model": public_free.PAID_KANT_MODEL}).encode()
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, method, path, body, headers): payloads.append(json.loads(body))
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr(public_free, "HTTPSConnection", Connection)
    client.complete("system", "user")
    assert payloads[0]["model"] == public_free.PAID_KANT_MODEL
    assert payloads[0]["max_tokens"] == 4096
    assert "reasoning" not in payloads[0]
    assert payloads[0]["provider"]["allow_fallbacks"] is False
    assert payloads[0]["provider"]["max_price"]["request"] == 0


@pytest.mark.parametrize("reasoning", ["true", "false", ""])
def test_paid_payload_omits_reasoning_for_all_global_settings(monkeypatch, reasoning):
    values = _multi(True, public_free.PAID_KANT_MODEL)
    if reasoning:
        values["TRIBUNAL_PUBLIC_REASONING_ENABLED"] = reasoning
    cfg = public_free.Settings.load(values, env={}, version="multi_llm")
    trial = public_free.PublicTrial(cfg)
    client = public_free.PublicClient(cfg, trial=trial,
                                      model=public_free.PAID_KANT_MODEL,
                                      participant="kant")
    quota = public_free.PublicQuota()
    monkeypatch.setattr(public_free, "quota", quota)
    quota.active = trial
    monkeypatch.setattr(public_free, "hybrid_budget", public_free.HybridBudget())
    seen = []
    class Response:
        status = 200
        def getheader(self, name): return None
        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode()
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, method, path, body, headers): seen.append(json.loads(body))
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr(public_free, "HTTPSConnection", Connection)
    client.complete("s", "u")
    assert "reasoning" not in seen[0]
