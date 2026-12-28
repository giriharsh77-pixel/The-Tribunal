import json

from tribunal import public_free
from tribunal.pipeline import run_case


MODELS = {
    "jon": "nvidia/nemotron-3.5-super-vl:free",
    "tyrion": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "daenerys": "particle-ai/particle-1:free",
    "grey_worm": "nvidia/nemotron-3.5-lightning:free",
    "kant": "openai/gpt-4.1-mini",
    "mill": "openai/gpt-4.1-nano",
    "arendt": "google/gemma-4-31b-it",
}


def _settings():
    return {
        "TRIBUNAL_PUBLIC_FREE_ENABLED": "true", "OPENROUTER_API_KEY": "fake",
        "TRIBUNAL_PUBLIC_SINGLE_MODEL": MODELS["jon"],
        "TRIBUNAL_PUBLIC_REVIEWER_MODEL": "vendor/reviewer:free",
        "TRIBUNAL_PUBLIC_HYBRID_ENABLED": "true",
        "TRIBUNAL_PUBLIC_ALLOW_IN_MEMORY_PAID_BUDGET": "true",
        "TRIBUNAL_PUBLIC_PAID_MODEL": MODELS["kant"],
        "TRIBUNAL_PUBLIC_PAID_MODEL_MILL": MODELS["mill"],
        "TRIBUNAL_PUBLIC_PAID_MODEL_ARENDT": MODELS["arendt"],
        **{f"TRIBUNAL_PUBLIC_MODEL_{k.upper()}": v for k, v in MODELS.items()},
    }


def test_production_identifiers_complete_both_versions_with_mock_http(monkeypatch, tmp_path):
    from tribunal.llm import MockClient
    from tribunal import public_free as lane
    calls = []

    class Response:
        status = 200
        def getheader(self, name): return None
        def read(self, size): return self.body

    class Connection:
        def __init__(self, host, timeout=None): self.response = Response()
        def request(self, method, path, body, headers):
            payload = json.loads(body)
            calls.append(payload)
            content = MockClient().complete(
                payload["messages"][0]["content"], payload["messages"][1]["content"]
            )
            self.response.body = json.dumps({
                "choices": [{"message": {"content": content}}],
                "model": payload["model"],
            }).encode()
        def getresponse(self): return self.response
        def close(self): pass

    monkeypatch.setattr(lane, "HTTPSConnection", Connection)
    settings = _settings()
    lane.hybrid_budget = lane.HybridBudget()
    with lane.public_trial(settings, confirmed=True, version="single_llm") as client:
        result = run_case(client, client, tmp_path / "v1", max_retries=0,
                          review_policy="standard_academic")
    assert len(calls) == 7
    assert len({call["model"] for call in calls}) == 1
    assert not any(call["model"] in public_free.PAID_MODELS.values() for call in calls)

    calls.clear()
    lane.hybrid_budget = lane.HybridBudget()
    with lane.public_trial(settings, confirmed=True, version="multi_llm") as client:
        result = run_case(client, client, tmp_path / "v2", max_retries=0,
                          review_policy="standard_academic")
    assert len(calls) == 7
    assert {call["model"] for call in calls} == set(MODELS.values())
    assert len(result["judges"]) == 3
    for participant, prompt, completion, request in (
        ("kant", .40, 1.60, 0), ("mill", .10, .40, 0), ("arendt", .13, .40, 0)
    ):
        payload = next(call for call in calls if call["model"] == MODELS[participant])
        assert payload["provider"]["max_price"] == {
            "prompt": prompt, "completion": completion, "request": request
        }
        assert "reasoning" not in payload
