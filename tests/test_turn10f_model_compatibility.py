import json

from tribunal import public_free


MODELS = {
    "jon": "nvidia/nemotron-3.5-super-vl:free",
    "tyrion": "recursive/flint-v1.1:free",
    "daenerys": "google/gemma-4-31b-it:free",
    "grey_worm": "nvidia/nemotron-3.5-lightning:free",
    "kant": "nvidia/nemotron-3-ultra-550b-a55b:free",
    "mill": "prime-intellect/intellect-4:free",
    "arendt": "google/gemma-4-26b-a4b-it:free",
}


def _settings(extra=None):
    values = {
        "TRIBUNAL_PUBLIC_FREE_ENABLED": "true",
        "OPENROUTER_API_KEY": "fake-key",
        "TRIBUNAL_BASE_URL": "https://openrouter.ai/api/v1",
        "TRIBUNAL_PUBLIC_FREE_MODEL": "openrouter/free",
        "TRIBUNAL_PUBLIC_REVIEWER_MODEL": "vendor/reviewer:free",
        "TRIBUNAL_PUBLIC_REASONING_ENABLED": "true",
        "TRIBUNAL_PUBLIC_JSON_MODE": "false",
    }
    values.update({f"TRIBUNAL_PUBLIC_MODEL_{key.upper()}": value
                   for key, value in MODELS.items()})
    values.update(extra or {})
    return public_free.Settings.load(values, env={}, version="multi_llm")


def test_v2_assignments_are_distinct_and_flint_omits_reasoning():
    settings = _settings()
    assert settings.models == MODELS
    flint = public_free.PublicClient(settings, model=MODELS["tyrion"])
    nemotron = public_free.PublicClient(settings, model=MODELS["jon"])
    assert flint.reasoning_omitted
    assert not nemotron.reasoning_omitted


def test_payload_reasoning_is_model_specific_and_configurable(monkeypatch):
    settings = _settings({"TRIBUNAL_PUBLIC_OMIT_REASONING_MODELS":
                          "google/gemma-4-31b-it:free"})
    payloads = []

    class Response:
        status = 200
        def getheader(self, name):
            return None
        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": "{}"}}],
                               "model": "test/model:free"}).encode()

    class Connection:
        def __init__(self, host, timeout=None):
            assert host == "openrouter.ai"
        def request(self, method, path, body, headers):
            payloads.append(json.loads(body))
        def getresponse(self):
            return Response()
        def close(self):
            pass

    monkeypatch.setattr(public_free, "HTTPSConnection", Connection)
    monkeypatch.setattr(public_free, "quota", public_free.PublicQuota())
    clients = [public_free.PublicClient(settings, model=MODELS[key])
               for key in ("tyrion", "jon", "daenerys")]
    public_free.quota.active = clients[0].trial
    for client in clients:
        client.trial = clients[0].trial
        client.complete("s", "u")
    assert "reasoning" not in payloads[0]
    assert "reasoning" in payloads[1]
    assert "reasoning" not in payloads[2]
    assert all(p["provider"]["allow_fallbacks"] is False
               and p["provider"]["max_price"]["request"] == 0 for p in payloads)
