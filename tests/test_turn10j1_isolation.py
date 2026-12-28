from tribunal import prompts
from tribunal.audit_analysis import inspect_context_isolation
from tribunal.validate import validate_judge
from tribunal.profiles import JUDGES


def test_prompt_version_and_full_question_ids():
    assert prompts.PROMPT_VERSION == "turn-10j1-v1"
    text = prompts.judge_system("mill", JUDGES["mill"], "full")
    for i in range(1, 6):
        assert f"MILL-Q{i}" in text


def test_structured_citation_paths_are_actionable():
    draft = {
        "verdict": "JUSTIFIED", "main_principle": "principle",
        "reasons": [{"reason": "inline (facts: F1)"}, {"reason": "inline (facts: F2)"}],
        "strongest_objection": {"objection": "o", "answer": "a"}, "doubt": "d",
        "limits_application": "l",
        "questions": [{"question_id": f"MILL-Q{i}", "answer": "a"} for i in range(1, 6)],
    }
    errors, _ = validate_judge(draft, key="mill", strict=True)
    assert "reasons[0].facts" in " ".join(errors)
    assert "questions[0].facts" in " ".join(errors)


def test_replaced_retry_input_fails_iso01():
    canonical = prompts.advocate_user()
    context = {
        "trial_id": "t", "review_policy": "standard_academic",
        "calls": [
            {"trial_id": "t", "call_id": "a", "stage": "advocate", "agent": k,
             "attempt": 1, "user_message": canonical}
            for k in ("jon", "tyrion", "daenerys", "grey_worm")
        ] + [{
            "trial_id": "t", "call_id": "r", "stage": "advocate", "agent": "jon",
            "attempt": 2, "user_message": "unrelated replacement",
        }],
    }
    result = inspect_context_isolation(context, {"advocates": {}})
    iso = next(x for x in result["checks"] if x["id"] == "ISO-01")
    assert iso["status"] == "FAIL"
