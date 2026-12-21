import json
from pathlib import Path

import pytest

from tribunal.experiments import order_effect, stability
from tribunal.llm import MockClient, extract_json
from tribunal.pipeline import PipelineError, call_with_validation, run_case
from tribunal.validate import validate_advocate, validate_judge


class FlakyClient:
    """Returns garbage first, then a valid answer from the mock."""
    model = "flaky"

    def __init__(self, bad_replies=1):
        self.bad = bad_replies
        self.inner = MockClient()

    def complete(self, system, user, temperature=None):
        if self.bad > 0:
            self.bad -= 1
            return "not json at all"
        return self.inner.complete(system, user, temperature)


class AlwaysBad:
    model = "bad"

    def complete(self, system, user, temperature=None):
        return json.dumps({"verdict": "MAYBE"})


def test_extract_json_handles_fences():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure! {"a": 2} hope that helps') == {"a": 2}


def test_full_run_with_mock(tmp_path):
    res = run_case(MockClient(), MockClient(), tmp_path, seed=1, shuffle=True)
    assert set(res["advocates"]) == {"jon", "tyrion", "daenerys", "grey_worm"}
    assert set(res["judges"]) == {"kant", "mill", "arendt"}
    for j in res["judges"].values():
        assert j["ok"] and j["output"]["verdict"] in ("JUSTIFIED", "NOT JUSTIFIED")
    assert (tmp_path / "results.json").exists()
    assert "merged" in res["note"]


def test_retry_recovers():
    from tribunal.pipeline import run_advocate
    r = run_advocate(FlakyClient(bad_replies=1), "jon", max_retries=2)
    assert r["ok"] and len(r["attempts"]) == 2


def test_gives_up_after_retries():
    r = call_with_validation(AlwaysBad(), "[ROLE:judge:kant]", "x",
                             lambda o: validate_judge(o, "kant"), max_retries=1)
    assert not r["ok"] and len(r["attempts"]) == 2


def test_advocate_validator_rules():
    good = json.loads(MockClient().complete("[ROLE:advocate:jon]", ""))
    assert validate_advocate(good)[0] == []
    long = dict(good, closing=" ".join(["word"] * 121))
    assert any("121 words" in e for e in validate_advocate(long)[0])
    badfact = json.loads(json.dumps(good))
    badfact["argument"][0]["facts"] = ["F99"]
    assert any("F99" in e for e in validate_advocate(badfact)[0])
    two = dict(good, argument=good["argument"][:2])
    assert any("exactly 3" in e for e in validate_advocate(two)[0])


def test_judge_validator_rules():
    good = json.loads(MockClient().complete("[ROLE:judge:mill]", "u"))
    assert validate_judge(good, "mill")[0] == []
    assert any("verdict" in e for e in validate_judge(dict(good, verdict="Justified"), "mill")[0])
    one = dict(good, reasons=good["reasons"][:1])
    assert any("at least 2" in e for e in validate_judge(one, "mill")[0])
    slogan = dict(good, doubt="This is the banality of evil.")
    assert any("banality" in e for e in validate_judge(slogan, "arendt")[0])


def test_failed_advocate_aborts(tmp_path):
    with pytest.raises(PipelineError):
        run_case(AlwaysBad(), MockClient(), tmp_path)


def test_experiments_run(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path)
    s = stability(MockClient(), tmp_path, n=3)
    assert set(s["per_judge"]) == {"kant", "mill", "arendt"}
    o = order_effect(MockClient(), tmp_path, n=3, seed=5)
    assert len(o["rows"]) == 3


def test_ablation_runs(tmp_path):
    from tribunal.experiments import ablation
    run_case(MockClient(), MockClient(), tmp_path)
    a = ablation(MockClient(), tmp_path, n=2)
    assert set(a["variants"]) == {"full", "no_questions", "name_only", "bare"}
    assert "all_agree_rate" in a["variants"]["full"]["agreement"]


def test_bare_prompt_has_no_persona():
    from tribunal.prompts import judge_system
    from tribunal.profiles import JUDGES
    p = JUDGES["kant"]
    full = judge_system("kant", p, "full")
    noq = judge_system("kant", p, "no_questions")
    bare = judge_system("kant", p, "bare")
    assert "QUESTIONS YOU MUST ASK" in full and "QUESTIONS YOU MUST ASK" not in noq
    assert "Kant" not in bare and "IDEAS YOU TAKE FROM THE BOOKS" not in bare


def test_persona_and_facts_with_mock(tmp_path):
    from tribunal.evals import fact_discipline, persona_fidelity
    run_case(MockClient(), MockClient(), tmp_path / "r1")
    run_case(MockClient(), MockClient(), tmp_path / "r2")
    runs = [tmp_path / "r1", tmp_path / "r2"]
    p = persona_fidelity(MockClient(), runs, tmp_path / "evals")
    assert p["agents"]["tyrion"]["n"] == 2
    assert p["agents"]["tyrion"]["items"]["raised_her"]["rate"] == 1.0
    f = fact_discipline(MockClient(), runs, tmp_path / "evals")
    assert f["agents"]["jon"]["problem_rate"] == 0.0
    assert (tmp_path / "evals" / "fact_discipline.md").exists()


def test_pack_review_rejects_unlabeled_prediction_then_accepts_revision():
    from tribunal.pipeline import run_advocate

    prediction = "Her armies would have answered any challenge with force."
    finding = "Argument 1 presents an untried alternative as certain."

    class ReviewedClient(MockClient):
        def complete(self, system, user, temperature=None):
            if "Review a single draft" in system:
                draft = json.loads(user)["draft"]
                findings = [finding] if draft["argument"][0]["point"] == prediction else []
                return json.dumps({"evidence": findings, "role": [], "required_output": []})
            draft = json.loads(super().complete(system, user, temperature))
            draft["argument"][0]["point"] = (
                "My guess, based on F1, is that her army could have resisted."
                if finding in user else prediction
            )
            return json.dumps(draft)

    result = run_advocate(ReviewedClient(), "jon")
    first, revised = result["attempts"]
    assert result["ok"]
    assert first["errors"] == ["evidence: " + finding]
    assert revised["pack_review"]["output"]["evidence"] == []


@pytest.mark.parametrize("review", [
    {"evidence": [], "role": ["No concrete example of responsibility."], "required_output": []},
    {"evidence": []},
])
def test_failed_judge_review_preserves_attempts_and_withholds_report(tmp_path, review):
    class RejectedJudge(MockClient):
        def complete(self, system, user, temperature=None):
            if "Review a single draft" in system:
                return json.dumps(review)
            return super().complete(system, user, temperature)

    with pytest.raises(PipelineError, match="Judge output failed"):
        run_case(MockClient(), RejectedJudge(), tmp_path, max_retries=0)
    judge = json.loads((tmp_path / "judges/arendt.json").read_text())
    assert not judge["ok"] and judge["attempts"][0]["errors"]
    assert not (tmp_path / "report.md").exists()
    assert not (tmp_path / "results.json").exists()
