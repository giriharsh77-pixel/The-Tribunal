from tribunal.profiles import JUDGES
from tribunal.prompts import judge_system
from tribunal.validate import normalize_judge_questions, validate_judge


def _judge_payload(key):
    return {
        "verdict": "JUSTIFIED", "main_principle": "principle",
        "reasons": [{"reason": "reason", "facts": ["F1"]}, {"reason": "reason", "facts": ["F2"]}],
        "strongest_objection": {"objection": "objection", "answer": "answer"},
        "doubt": "doubt", "limits_application": "limits",
        "questions": [
            {"question_id": f"{key.upper()}-Q{i}", "answer": f"answer-{i}", "facts": ["F1"]}
            for i in reversed(range(1, 6))
        ],
    }


def test_id_only_reversed_questions_validate_and_normalize():
    for key in JUDGES:
        payload = _judge_payload(key)
        errors, _ = validate_judge(payload, key, strict=True)
        assert not errors
        normalized = normalize_judge_questions(payload, key)
        assert [q["question_id"] for q in normalized["questions"]] == [
            f"{key.upper()}-Q{i}" for i in range(1, 6)
        ]
        assert normalized["questions"][0]["question"] == JUDGES[key]["questions"][0]
        assert normalized["questions"][0]["answer"] == "answer-1"


def test_wrong_and_conflicting_ids_rejected():
    payload = _judge_payload("kant")
    payload["questions"][0]["question_id"] = "MILL-Q1"
    errors, _ = validate_judge(payload, "kant", strict=True)
    assert errors
    payload = _judge_payload("kant")
    payload["questions"][0]["question"] = "not canonical"
    errors, _ = validate_judge(payload, "kant", strict=True)
    assert errors


def test_ablation_prompts_do_not_include_question_ids():
    for key in JUDGES:
        assert "question_id" not in judge_system(key, JUDGES[key], "no_questions")
        assert "question_id" not in judge_system(key, JUDGES[key], "name_only")
        assert "question_id" not in judge_system(key, JUDGES[key], "bare")
