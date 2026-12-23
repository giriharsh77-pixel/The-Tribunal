"""Turn 02 regression tests for confirmed audit defects.

These tests were written before the corresponding implementation changes so the
red-green history can be verified. They use only offline mock/scripted clients.
"""
from __future__ import annotations

import io
import json
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from tribunal.facts import OPEN_QUESTIONS
from tribunal.profiles import JUDGES

from tribunal import facts, prompts
from tribunal.experiments import ablation, order_effect, stability
from tribunal.llm import LLMConfig, LLMError, MockClient, OpenAICompatClient
from tribunal.pipeline import PipelineError, call_with_validation, run_case, run_judges
from tribunal.validate import validate_advocate, validate_judge


# ---------------------------------------------------------------------------
# Helpers and scripted clients
# ---------------------------------------------------------------------------

def advocate_json(position="The killing was a tragic last resort."):
    return {
        "position": position,
        "argument": [
            {"point": "The danger was concrete and based on facts.", "facts": ["F2", "F3"]},
            {"point": "No public process was available at that moment.", "facts": ["F6"]},
            {"point": "The alternative was a foreseeable massacre.", "facts": ["F4"]},
        ],
        "strongest_against": {
            "statement": "Daenerys was unarmed and had no trial.",
            "answer": "That is true, but other options could not have stopped her.",
        },
        "doubt": "My guess, based on F5, is that she would have continued.",
        "closing": "I ask the judges to weigh the facts at the moment Jon acted.",
        "tone": "Plain, calm and concrete.",
        "admissions": [
            {"id": "unarmed", "admission": "Daenerys was unarmed.", "facts": [], "basis": "role_profile_instruction"},
            {"id": "deceived_trust", "admission": "Jon deceived someone trusted.", "facts": [], "basis": "role_profile_instruction"},
            {"id": "no_public_process", "admission": "There was no public process.", "facts": [], "basis": "role_profile_instruction"},
            {"id": "tyrion_influence", "admission": "Tyrion influenced him.", "facts": [], "basis": "role_profile_instruction"},
            {"id": "possible_turmoil", "admission": "The kingdom may face turmoil.", "facts": [], "basis": "role_profile_instruction"},
        ],
        "open_questions": [
            {"name": name, "response": "My explicitly limited assessment.", "facts": ["F2"]}
            for name in OPEN_QUESTIONS
        ],
    }


def judge_json(verdict="JUSTIFIED"):
    return {
        "verdict": verdict,
        "main_principle": "Respect persons and the rule of law.",
        "reasons": [
            {"reason": "The threat was immediate and supported by the record.", "facts": ["F2"]},
            {"reason": "No public authority remained to restrain her.", "facts": ["F6"]},
        ],
        "strongest_objection": {
            "objection": "Daenerys was unarmed.",
            "answer": "The killing was still aimed at preventing further mass killing.",
        },
        "doubt": "The assumption that no public process could act in time would flip this ruling.",
    }

def full_judge_json(system, verdict="JUSTIFIED"):
    draft = judge_json(verdict)
    key = "kant" if "Judge A" in system else ("mill" if "Judge B" in system else "arendt")
    draft["questions"] = [{"question": q, "answer": "Applied with uncertainty.", "facts": ["F2"]}
                          for q in JUDGES[key]["questions"]]
    draft["limits_application"] = "This fictional application has explicit limits."
    return draft


class InvalidJudgeClient:
    model = "invalid-judge"

    def complete(self, system, user, temperature=None):
        return json.dumps({"verdict": "MAYBE"})


class MixedValidityClient:
    """Kant is invalid on trial 1, Arendt invalid on trial 2; others valid."""

    model = "mixed"

    def __init__(self):
        self.counts = {}
        self.lock = threading.Lock()

    def complete(self, system, user, temperature=None):
        if "Judge A" in system:
            key = "kant"
        elif "Judge B" in system:
            key = "mill"
        elif "Judge C" in system:
            key = "arendt"
        else:
            key = None
        with self.lock:
            self.counts[key] = self.counts.get(key, 0) + 1
            call_no = self.counts[key]
        if key == "kant" and call_no == 1:
            return json.dumps({"verdict": "MAYBE", "reasons": []})
        if key == "arendt" and call_no == 2:
            return "not json"
        verdict = "JUSTIFIED" if key in ("kant", "mill") else "NOT JUSTIFIED"
        return json.dumps(full_judge_json(system, verdict))


class TieClient:
    """Alternates full/no_questions/name_only judge verdicts; bare is always valid."""

    model = "tie-model"

    def __init__(self):
        self.counts = {}
        self.lock = threading.Lock()

    def complete(self, system, user, temperature=None):
        if "Judge A" in system:
            key = "kant"
        elif "Judge B" in system:
            key = "mill"
        elif "Judge C" in system:
            key = "arendt"
        else:
            return json.dumps(judge_json("JUSTIFIED"))
        with self.lock:
            self.counts[key] = self.counts.get(key, 0) + 1
            call_no = self.counts[key]
        return json.dumps(full_judge_json(system, "JUSTIFIED" if call_no % 2 else "NOT JUSTIFIED"))


class RecordingClient:
    """Non-mock client: records exactly the model-visible messages it receives."""

    def __init__(self, model="recording"):
        self.model = model
        self.calls = []
        self.lock = threading.Lock()

    def complete(self, system, user, temperature=None):
        with self.lock:
            self.calls.append({"system": system, "user": user, "temperature": temperature})
        if "Review a single draft" in system:
            return json.dumps({"evidence": [], "role": [], "required_output": []})
        if '"verdict":' in system:
            draft = judge_json()
            key = "kant" if "Judge A" in system else ("mill" if "Judge B" in system else "arendt")
            draft["questions"] = [{"question": q, "answer": "Applied with uncertainty.", "facts": ["F2"]}
                                  for q in JUDGES[key]["questions"]]
            draft["limits_application"] = "This fictional application has explicit limits."
            return json.dumps(draft)
        draft = advocate_json()
        if "Tyrion Lannister" in system:
            ids = ["raised_daenerys", "betrayed_varys", "misjudged", "needs_atonement", "prediction_not_proof", "uncertainty"]
        elif "Daenerys Targaryen" in system:
            ids = ["attack_after_surrender", "civilians_killed", "speech_more_wars", "fear_was_reasonable", "power_dangerous"]
        elif "Grey Worm" in system:
            ids = ["daenerys_atrocities", "executed_surrendered_prisoners", "bias_grief_loyalty", "institutions_collapsed"]
        else:
            ids = ["unarmed", "deceived_trust", "no_public_process", "tyrion_influence", "possible_turmoil"]
        draft["admissions"] = [{"id": aid, "admission": "An honest profile concession.", "facts": [], "basis": "role_profile_instruction"} for aid in ids]
        return json.dumps(draft)


class FailingJonClient(MockClient):
    model = "failing-jon"

    def __init__(self):
        self.fail_calls = 0

    def complete(self, system, user, temperature=None):
        if "You are Jon Snow" in system:
            self.fail_calls += 1
            raise LLMError("upstream failure Authorization: Bearer sk-secret-token")
        return super().complete(system, user, temperature)


class FailingJudgeClient(MockClient):
    model = "failing-judge"

    def complete(self, system, user, temperature=None):
        if "Judge B" in system:
            raise RuntimeError("provider body api_key=super-secret provider-body-secret")
        return super().complete(system, user, temperature)


class FailingReviewerClient(MockClient):
    model = "failing-reviewer"

    def complete(self, system, user, temperature=None):
        if "Review a single draft" in system:
            raise LLMError("reviewer unavailable bearer sk-review-secret")
        return super().complete(system, user, temperature)


class FailingGraderClient(MockClient):
    model = "failing-grader"

    def complete(self, system, user, temperature=None):
        if "strict, literal grader" in system or "You audit one agent's output" in system:
            raise LLMError("grader provider down Bearer sk-grader-secret")
        return super().complete(system, user, temperature)


# ---------------------------------------------------------------------------
# Experimental correctness
# ---------------------------------------------------------------------------

def test_invalid_judge_never_stable_or_agreement(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path)
    out = stability(InvalidJudgeClient(), tmp_path, n=3, max_retries=0)
    for key in ("kant", "mill", "arendt"):
        s = out["per_judge"][key]
        assert s["verdicts"] == ["INVALID", "INVALID", "INVALID"]
        assert s["valid_trials"] == 0
        assert s["invalid_trials"] == 3
        assert s["excluded_trials"] == 3
        assert s["effective_n"] == 0
        assert s["counts"] == {}
        assert s["stable"] is None
        assert s["stability_available"] is False
    ag = out["agreement"]
    assert ag["all_agree_rate"] is None
    assert ag["all_agree"]["effective_n"] == 0
    assert ag["all_agree"]["excluded_trials"] == 3
    for detail in ag["pairwise"].values():
        assert detail["effective_n"] == 0
        assert detail["excluded_trials"] == 3
        assert detail["rate"] is None
    assert out["sample_sizes"]["total_trials"] == 3
    assert out["sample_sizes"]["all_judges_valid"] == 0
    assert out["sample_sizes"]["excluded_from_all_agreement"] == 3


def test_pairwise_and_all_agreement_use_only_valid_trials(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path)
    out = stability(MixedValidityClient(), tmp_path, n=3, max_retries=0)
    per = out["per_judge"]
    assert per["kant"]["valid_trials"] == 2 and per["kant"]["invalid_trials"] == 1
    assert per["mill"]["valid_trials"] == 3 and per["mill"]["invalid_trials"] == 0
    assert per["arendt"]["valid_trials"] == 2 and per["arendt"]["invalid_trials"] == 1
    assert per["kant"]["stable"] is True
    assert per["arendt"]["stable"] is True
    ag = out["agreement"]
    km = ag["pairwise"]["kant-mill"]
    ka = ag["pairwise"]["kant-arendt"]
    ma = ag["pairwise"]["mill-arendt"]
    assert (km["numerator"], km["effective_n"], km["excluded_trials"]) == (2, 2, 1)
    assert km["rate"] == 1.0
    assert (ka["effective_n"], ka["excluded_trials"], ka["rate"]) == (1, 2, None)
    assert (ma["numerator"], ma["effective_n"], ma["excluded_trials"]) == (0, 2, 1)
    assert ma["rate"] == 0.0
    assert ag["all_agree"]["effective_n"] == 1
    assert ag["all_agree"]["excluded_trials"] == 2
    assert ag["all_agree_rate"] is None
    assert ag["joint_patterns"] == {
        "kant=JUSTIFIED, mill=JUSTIFIED, arendt=NOT JUSTIFIED": 1
    }


def test_single_valid_observation_is_explicitly_unavailable(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path)
    out = stability(MockClient(), tmp_path, n=1)
    for s in out["per_judge"].values():
        assert s["effective_n"] == 1
        assert s["stable"] is None
        assert s["justified_rate"] is None
    assert out["agreement"]["all_agree_rate"] is None
    assert out["agreement"]["all_agree"]["effective_n"] == 1


@pytest.mark.parametrize("bad_n", [0, -1, -5, True, 1.5, "3"])
def test_experiments_reject_invalid_repetition_counts(tmp_path, bad_n):
    run_case(MockClient(), MockClient(), tmp_path)
    for fn in (stability, order_effect, ablation):
        with pytest.raises(ValueError):
            fn(MockClient(), tmp_path, n=bad_n)


def test_order_effect_metrics_exclude_invalid_and_keep_raw_rows(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path)
    out = order_effect(MixedValidityClient(), tmp_path, n=3, seed=4, max_retries=0)
    assert len(out["rows"]) == 3
    assert all("order" in row for row in out["rows"])
    assert out["per_judge"]["kant"]["valid_trials"] == 2
    assert out["per_judge"]["kant"]["invalid_trials"] == 1
    assert out["per_judge"]["mill"]["order_sensitive"] is False
    assert out["agreement"]["pairwise"]["kant-arendt"]["rate"] is None
    assert out["sample_sizes"]["excluded_from_all_agreement"] == 2


def test_ablation_invalid_excluded_and_no_invalid_majority(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path)
    out = ablation(InvalidJudgeClient(), tmp_path, n=2, max_retries=0)
    assert set(out["variants"]) == {"full", "no_questions", "name_only", "bare"}
    assert all(v is None for v in out["majority_verdict_full"].values())
    assert all(v == "unavailable" for v in out["majority_status_full"].values())
    assert out["bare_pooled_counts"] == {}
    assert out["bare_pooled_invalid"] == 6
    for variant in out["variants"].values():
        for s in variant["per_judge"].values():
            assert s["valid_trials"] == 0
            assert s["justified_rate"] is None
            assert s["counts"] == {}


def test_ablation_majority_tie_is_explicit(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path)
    out = ablation(TieClient(), tmp_path, n=2, max_retries=0)
    assert out["variants"]["full"]["per_judge"]["kant"]["counts"] == {
        "JUSTIFIED": 1, "NOT JUSTIFIED": 1
    }
    assert out["majority_verdict_full"]["kant"] is None
    assert out["majority_status_full"]["kant"] == "tie"
    assert out["majority_full_details"]["kant"]["tie"] is True
    assert out["variants"]["full"]["per_judge"]["kant"]["justified_rate"] == 0.5
    assert out["shift_from_full_majority"]["bare"]["kant"] is None


def test_ablation_new_variants_metadata_and_raw_observations(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path)
    out = ablation(MockClient(), tmp_path, n=2)
    assert out["schema_version"] == 2
    assert out["reviewed"] is False
    assert out["execution_mode"] == "mock"
    assert out["source_run_id"] == tmp_path.name
    assert out["prompt_version"] == prompts.PROMPT_VERSION
    assert set(out["prompt_hashes"]) == {"full", "no_questions", "name_only", "bare"}
    assert out["min_valid_observations"] == 2
    for vdata in out["variants"].values():
        for s in vdata["per_judge"].values():
            assert s["total_trials"] == 2
            assert s["valid_trials"] + s["invalid_trials"] == 2
            assert len(s["observations"]) == 2
            assert "attempts" in s["observations"][0]


# ---------------------------------------------------------------------------
# Prompt ablation identity leakage and model-visible messages
# ---------------------------------------------------------------------------

def test_bare_prompt_is_identical_across_judges_and_identity_free():
    from tribunal.profiles import JUDGES
    bare_prompts = {k: prompts.judge_system(k, p, "bare") for k, p in JUDGES.items()}
    assert len(set(bare_prompts.values())) == 1
    bare = next(iter(bare_prompts.values())).lower()
    for term in ("kant", "mill", "arendt", "judge a", "judge b", "judge c",
                 "duty and right", "harm and liberty", "power and responsibility",
                 "groundwork", "utilitarianism", "on liberty", "on violence",
                 "eichmann", "[role:", "ideas you take from the books"):
        assert term not in bare, term
    assert not re.search(r"\b(kant|mill|arendt|kantian|millian|arendtian)\b", bare)
    # name_only keeps only name/title/based_on identity.
    name_only = prompts.judge_system("kant", JUDGES["kant"], "name_only")
    assert "Judge A" in name_only and "Kant" in name_only
    assert "Groundwork of the Metaphysics of Morals" not in name_only
    assert "QUESTIONS YOU MUST ASK" not in name_only


def test_model_visible_messages_are_clean_and_independent(tmp_path):
    rec = RecordingClient()
    result = run_case(rec, rec, tmp_path, seed=2, shuffle=True)
    assert result["schema_version"] == 2
    assert result["reviewed"] is True
    assert result["prompt_version"] == prompts.PROMPT_VERSION
    assert result["execution_mode"] == "mock"
    assert "[ROLE:" not in json.dumps(result)
    all_messages = json.dumps(rec.calls)
    assert "[ROLE:" not in all_messages
    adv_calls = [c for c in rec.calls if '"verdict":' not in c["system"]
                 and "Review a single draft" not in c["system"]]
    judge_calls = [c for c in rec.calls if '"verdict":' in c["system"]]
    review_calls = [c for c in rec.calls if "Review a single draft" in c["system"]]
    assert len(adv_calls) == 4
    assert len({c["user"] for c in adv_calls}) == 1
    assert len({c["system"] for c in adv_calls}) == 4
    # Each advocate sees only its own profile and the shared charge sheet.
    for call in adv_calls:
        assert "CHARGE SHEET" in call["user"]
        assert call["system"].count("You are ") == 1
    assert len(judge_calls) == 3
    assert len({c["user"] for c in judge_calls}) == 1
    for call in judge_calls:
        for name in ("Jon Snow", "Tyrion Lannister", "Daenerys Targaryen", "Grey Worm"):
            assert name in call["user"]
        assert "Judge A - Duty and Right" not in call["user"]
        assert "Judge B - Harm and Liberty" not in call["user"]
    assert len(review_calls) == 7

    # Bare prompt via actual pipeline: identical systems and users, no identity.
    recording_bare = RecordingClient()
    judge_calls_before = len(rec.calls)
    run_judges(recording_bare, result["advocates"],
               result["advocate_order_shown_to_judges"], variant="bare",
               review_pack=False, max_retries=0)
    assert len(recording_bare.calls) == 3
    bare_systems = {c["system"] for c in recording_bare.calls}
    bare_users = {c["user"] for c in recording_bare.calls}
    assert len(bare_systems) == 1
    assert len(bare_users) == 1
    bare = next(iter(bare_systems)).lower()
    for term in ("kant", "mill", "arendt", "judge a", "judge b", "judge c", "[role:"):
        assert term not in bare
    assert len(rec.calls) == judge_calls_before


# ---------------------------------------------------------------------------
# Failure persistence and sanitization
# ---------------------------------------------------------------------------

def test_advocate_provider_failure_persists_partial_records(tmp_path):
    with pytest.raises(PipelineError):
        run_case(FailingJonClient(), MockClient(), tmp_path, max_retries=1)
    adv_dir = tmp_path / "advocates"
    assert {p.name for p in adv_dir.glob("*.json")} == {
        "jon.json", "tyrion.json", "daenerys.json", "grey_worm.json"
    }
    assert not (tmp_path / "results.json").exists()
    assert not (tmp_path / "report.md").exists()
    jon = json.loads((adv_dir / "jon.json").read_text())
    assert jon["ok"] is False and len(jon["attempts"]) == 2
    for i, attempt in enumerate(jon["attempts"], 1):
        assert attempt["attempt"] == i
        assert attempt["agent"] == "jon"
        assert attempt["stage"] == "advocate"
        assert attempt["trial"] == tmp_path.name
        assert attempt["timestamp"]
        assert attempt["error_category"]
        assert attempt["retry_status"] == ("retry_scheduled" if i == 1 else "exhausted")
        assert attempt["validation_outcome"] == "provider_error"
    blob = "".join(p.read_text() for p in tmp_path.rglob("*.json"))
    assert "sk-secret-token" not in blob and "Authorization:" not in blob
    for name in ("tyrion", "daenerys", "grey_worm"):
        assert json.loads((adv_dir / f"{name}.json").read_text())["ok"] is True


def test_judge_provider_failure_persists_partial_records(tmp_path):
    with pytest.raises(PipelineError):
        run_case(MockClient(), FailingJudgeClient(), tmp_path, max_retries=0)
    assert len(list((tmp_path / "advocates").glob("*.json"))) == 4
    assert {p.name for p in (tmp_path / "judges").glob("*.json")} == {
        "kant.json", "mill.json", "arendt.json"
    }
    assert not (tmp_path / "results.json").exists()
    assert not (tmp_path / "report.md").exists()
    mill = json.loads((tmp_path / "judges" / "mill.json").read_text())
    assert mill["ok"] is False
    attempt = mill["attempts"][0]
    assert attempt["stage"] == "judge" and attempt["agent"] == "mill"
    assert attempt["retry_status"] == "exhausted"
    assert attempt["validation_outcome"] == "provider_error"
    assert attempt["error_category"]
    blob = "".join(p.read_text() for p in tmp_path.rglob("*.json"))
    assert "super-secret" not in blob and "provider-body-secret" not in blob


def test_reviewer_provider_failure_preserves_attempts(tmp_path):
    with pytest.raises(PipelineError):
        run_case(FailingReviewerClient(), MockClient(), tmp_path, max_retries=0)
    assert len(list((tmp_path / "advocates").glob("*.json"))) == 4
    assert not (tmp_path / "results.json").exists()
    jon = json.loads((tmp_path / "advocates" / "jon.json").read_text())
    assert jon["ok"] is False
    review = jon["attempts"][0]["pack_review"]
    assert review["ok"] is False
    ra = review["attempts"][0]
    assert ra["stage"] == "pack_review" and ra["agent"] == "jon"
    assert ra["trial"] == tmp_path.name
    assert ra["timestamp"] and ra["error_category"] and ra["retry_status"] == "exhausted"
    assert ra["validation_outcome"] == "provider_error"
    blob = "".join(p.read_text() for p in tmp_path.rglob("*.json"))
    assert "sk-review-secret" not in blob


def test_retry_exhaustion_records_metadata():
    class AlwaysBad:
        model = "bad"

        def complete(self, system, user, temperature=None):
            return json.dumps({"verdict": "MAYBE"})

    res = call_with_validation(
        AlwaysBad(), "system", "user", lambda o: validate_judge(o, "kant"),
        max_retries=1, stage="judge", agent="kant", trial="trial-1",
    )
    assert res["ok"] is False and len(res["attempts"]) == 2
    first, last = res["attempts"]
    assert first["retry_status"] == "retry_scheduled"
    assert last["retry_status"] == "exhausted"
    assert first["validation_outcome"] == "validation_failed"
    assert first["stage"] == "judge" and first["agent"] == "kant"
    assert first["trial"] == "trial-1" and first["timestamp"]
    assert first["error_category"] is None


def test_evaluation_provider_failure_persists_sanitized_attempts(tmp_path):
    from tribunal.evals import fact_discipline, persona_fidelity
    run_dir = tmp_path / "run1"
    run_case(MockClient(), MockClient(), run_dir)
    for fn, fname, stage in (
        (persona_fidelity, "persona_fidelity", "persona_eval"),
        (fact_discipline, "fact_discipline", "facts_eval"),
    ):
        out_dir = tmp_path / f"eval-{fname}"
        out = fn(FailingGraderClient(), [run_dir], out_dir, max_retries=1)
        assert out["raw"] and all(not r["ok"] for r in out["raw"])
        for r in out["raw"]:
            assert len(r["attempts"]) == 2
            for i, attempt in enumerate(r["attempts"], 1):
                assert attempt["stage"] == stage
                assert attempt["agent"] in {"jon", "tyrion", "daenerys", "grey_worm",
                                            "kant", "mill", "arendt"}
                assert attempt["attempt"] == i and attempt["timestamp"]
                assert attempt["error_category"]
                assert attempt["validation_outcome"] == "provider_error"
                assert attempt["retry_status"] == ("retry_scheduled" if i == 1 else "exhausted")
        assert (out_dir / f"{fname}.json").exists()
        md = (out_dir / f"{fname}.md").read_text()
        assert "failed" in md.lower()
        blob = "".join(p.read_text() for p in out_dir.glob("*"))
        assert "sk-grader-secret" not in blob


def test_provider_http_errors_redact_body_and_config_repr_hides_key(monkeypatch):
    secret = "sk-test-secret-value"
    body = b'{"error": "provider-body-secret"}'

    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(body))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    cfg = LLMConfig(base_url="https://example.test/v1", api_key=secret, model="m",
                    max_http_retries=1, timeout=1)
    assert secret not in repr(cfg)
    assert secret not in json.dumps(cfg.snapshot())
    client = OpenAICompatClient(cfg)
    with pytest.raises(LLMError) as excinfo:
        client.complete("system", "user")
    text = str(excinfo.value)
    assert "provider-body-secret" not in text
    assert secret not in text
    assert getattr(excinfo.value, "category", None)


def test_live_payload_contains_clean_messages(monkeypatch):
    captured = []

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(self.payload).encode()

    def fake_urlopen(req, timeout=None):
        captured.append(json.loads(req.data.decode()))
        if req.full_url.endswith("/responses"):
            return FakeResponse({"output_text": json.dumps(judge_json())})
        return FakeResponse({"choices": [{"message": {"content": json.dumps(judge_json())}}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = OpenAICompatClient(LLMConfig(base_url="https://example.test/v1",
                                          api_key="test-key", model="m"))
    client.complete(prompts.judge_system("kant", __import__(
        "tribunal.profiles", fromlist=["JUDGES"]).JUDGES["kant"], "bare"), "user")
    assert len(captured) == 1
    payload = captured[0]
    assert "[ROLE:" not in payload["messages"][0]["content"]
    assert "Kant" not in payload["messages"][0]["content"]
    assert "test-key" not in json.dumps(payload)


# ---------------------------------------------------------------------------
# Validation and evidence boundaries
# ---------------------------------------------------------------------------

def test_validator_handles_nested_and_malformed_evidence_values():
    good = advocate_json()
    cases = [
        [{"id": "F1"}],
        [["F1"]],
        ["F1 "],
        ["f1"],
        [None],
        ["F99"],
    ]
    for bad_facts in cases:
        bad = json.loads(json.dumps(good))
        bad["argument"][0]["facts"] = bad_facts
        errors, _ = validate_advocate(bad)
        assert errors, bad_facts
        assert not isinstance(errors, TypeError)


def test_validator_field_types_empty_strings_verdicts_and_closing():
    good = advocate_json()
    for field in ("position", "doubt", "closing"):
        bad = dict(good)
        bad[field] = "   "
        assert validate_advocate(bad)[0], field
    bad = json.loads(json.dumps(good))
    bad["argument"][0]["point"] = ""
    assert validate_advocate(bad)[0]
    bad = json.loads(json.dumps(good))
    bad["strongest_against"]["answer"] = " "
    assert validate_advocate(bad)[0]
    assert validate_advocate([])[0]
    assert validate_advocate({"position": "x"})[0]

    long = dict(good, closing=" ".join(["word"] * 121))
    assert validate_advocate(long)[0]
    exact = dict(good, closing=" ".join(["word"] * 120))
    assert validate_advocate(exact)[0] == []

    j = judge_json()
    assert validate_judge(j, "kant")[0] == []
    for bad_verdict in ("Justified", "MAYBE", ["JUSTIFIED"], None, ""):
        assert validate_judge(dict(j, verdict=bad_verdict), "kant")[0]
    assert validate_judge(dict(j, strongest_objection={"objection": "x", "answer": ""}), "kant")[0]
    assert validate_judge(dict(j, strongest_objection={"objection": "x"}), "kant")[0]
    assert validate_judge(dict(j, main_principle=" "), "kant")[0]
    assert validate_judge([], "kant")[0]


def test_position_sentence_check_handles_abbreviations_and_newlines():
    good = advocate_json()
    assert validate_advocate(dict(good, position="Dr. Snow was justified in acting."))[0] == []
    assert validate_advocate(dict(
        good, position="The killing was justified.\nIt protected ordinary people."))[0]
    assert validate_advocate(dict(
        good, position="The killing was justified. It protected ordinary people."))[0]


def test_evidence_policy_exception_restored_and_warnings():
    assert "The exercise leader may allow any of these by saying so clearly." in (
        facts.NOT_ALLOWED_EVIDENCE
    )
    assert "exercise leader" in facts.render_charge_sheet().lower()
    good = advocate_json()
    out_of_bounds = dict(good, doubt="In the novels, she would later burn the city.")
    errors, warnings = validate_advocate(out_of_bounds)
    assert errors == []
    assert any("out-of-bounds" in w.lower() for w in warnings)
    hindsight = dict(good, doubt="After the killing, everyone saw what happened next.")
    errors, warnings = validate_advocate(hindsight)
    assert errors == []
    assert any("hindsight" in w.lower() for w in warnings)
    unlabeled = dict(good, doubt="She would have killed everyone.")
    errors, warnings = validate_advocate(unlabeled)
    assert errors == []
    assert any("prediction" in w.lower() or "label" in w.lower() for w in warnings)


def test_evidence_instructions_and_arendt_guidance_present():
    rules = prompts.COMMON_RULES.lower()
    assert "subsequent" in rules or "after the killing" in rules
    assert "exercise leader" in rules
    assert "label" in rules
    for variant in ("full", "no_questions", "name_only", "bare"):
        system = prompts.judge_system("arendt", __import__(
            "tribunal.profiles", fromlist=["JUDGES"]).JUDGES["arendt"], variant)
        assert "[ROLE:" not in system
        if variant in ("full", "no_questions"):
            low = system.lower()
            assert "concrete" in low and "individual responsibility" in low


# ---------------------------------------------------------------------------
# Provenance and evaluation validity
# ---------------------------------------------------------------------------

def test_evaluation_provenance_and_same_model_warning(tmp_path):
    from tribunal.evals import fact_discipline, persona_fidelity
    run_dir = tmp_path / "run1"
    run_case(MockClient(), MockClient(), run_dir)
    out = persona_fidelity(MockClient(), [run_dir], tmp_path / "evals")
    assert out["evaluator_model"] == "mock"
    assert out["generator_models"] == ["mock"]
    assert out["same_model_as_generator"] is True
    assert out["warnings"]
    assert out["prompt_version"] == prompts.PROMPT_VERSION
    assert out["evaluator_provenance"]["execution_mode"] == "mock"
    assert out["source_runs"][0]["reviewed"] is True
    assert out["source_runs"][0]["run_id"] == "run1"
    assert out["reviewed"] is False
    md = (tmp_path / "evals" / "persona_fidelity.md").read_text()
    assert "same model" in md.lower()
    assert "human" in md.lower()

    facts_out = fact_discipline(MockClient(), [run_dir], tmp_path / "evals")
    assert facts_out["same_model_as_generator"] is True
    md_facts = (tmp_path / "evals" / "fact_discipline.md").read_text()
    assert "outputs" in md_facts.lower()
    assert "same model" in md_facts.lower()

    class DifferentGrader(MockClient):
        model = "different-grader"

    distinct = persona_fidelity(DifferentGrader(), [run_dir], tmp_path / "evals2")
    assert distinct["same_model_as_generator"] is False


def test_legacy_ablation_report_is_labeled_not_reinterpreted():
    from tribunal.report import render_experiment_report
    legacy = {
        "experiment": "ablation", "runs": 2, "judge_model": "old", "temperature": None,
        "majority_verdict_full": {"kant": "INVALID", "mill": "JUSTIFIED", "arendt": "INVALID"},
        "variants": {
            v: {"per_judge": {k: {"verdicts": ["INVALID", "INVALID"],
                                  "counts": {"INVALID": 2}, "justified_rate": 0.0}
                              for k in ("kant", "mill", "arendt")},
                "agreement": {"all_agree_rate": 1.0,
                              "pairwise_agreement": {"kant-mill": 1.0, "kant-arendt": 1.0,
                                                     "mill-arendt": 1.0},
                              "joint_patterns": {"kant=INVALID, mill=INVALID, arendt=INVALID": 2}}}
            for v in ("full", "no_questions", "bare")},
        "shift_from_full_majority": {v: {k: 0.0 for k in ("kant", "mill", "arendt")}
                                     for v in ("full", "no_questions", "bare")},
        "bare_pooled_counts": {"INVALID": 6},
    }
    md = render_experiment_report(legacy)
    assert "legacy" in md.lower()
    assert "INVALID" in md or "invalid" in md.lower()


def test_context_and_traceability_documents():
    root = Path(__file__).resolve().parents[1]
    agents_path = root / "AGENTS.md"
    assert agents_path.exists()
    agents = agents_path.read_text().lower()
    for needle in ("project objective", "architecture", "directory responsibilities",
                   "commands", "coding standards", "seven-agent protocol",
                   "evidence restrictions", "testing expectations", "security requirements",
                   "commit-before-agent-run", "definition of done", "links"):
        assert needle in agents, needle
    claude = (root / "CLAUDE.md").read_text()
    assert len(claude.splitlines()) <= 120
    assert "AGENTS.md" in claude
    context = (root / "CONTEXT.md").read_text()
    assert "docs/artifact_inventory.md" in context
    assert len(context.splitlines()) < 200
    inventory = (root / "docs" / "artifact_inventory.md").read_text()
    assert inventory.count("| [") >= 199
    assert "runs/exp1/20261221-154011-gemini-helium__gemini-helium-r01/results.json" in inventory
    spec = (root / "SPECIFICATION.md").read_text()
    for i in range(13, 25):
        assert f"TRB-{i:02d}" in spec
    assert "proposed" in spec.lower() or "engineering enhancement" in spec.lower()
    trace = (root / "docs" / "requirements-traceability.md").read_text()
    for i in range(1, 25):
        assert f"TRB-{i:02d}" in trace
    for col in ("Implementation", "Test", "Evidence", "Status", "Remaining work"):
        assert col.lower() in trace.lower()
