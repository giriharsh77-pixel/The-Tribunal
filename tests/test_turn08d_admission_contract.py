from tribunal.profiles import ADVOCATES
from tribunal.prompts import ADVOCATE_SCHEMA, ADMISSION_DECISION_TABLE, advocate_system, advocate_user
from tribunal.validate import MANDATORY_ADMISSION_IDS, validate_advocate


def _draft(key):
    return {
        "position": "The killing was justified.",
        "argument": [{"point": "Point", "facts": ["F1"]}] * 3,
        "strongest_against": {"statement": "Opposition", "answer": "Answer"},
        "doubt": "Uncertainty remains.",
        "closing": "A concise closing.",
        "tone": "measured",
        "admissions": [
            {"id": item, "admission": "Concession", "basis": "agreed_fact", "facts": ["F1"]}
            for item in MANDATORY_ADMISSION_IDS[key]
        ],
        "open_questions": [
            {"name": name, "response": "Response", "facts": ["F1"]}
            for name in ("Urgency", "Necessity", "Authority", "Motive", "Proportion", "Responsibility")
        ],
    }


def test_prompt_contains_unambiguous_admission_table_and_self_check():
    prompt = advocate_user()
    assert ADMISSION_DECISION_TABLE in advocate_system("jon", ADVOCATES["jon"])
    assert "facts MUST be exactly []" in prompt
    assert "silently verify" in prompt
    assert '"argument"' in ADVOCATE_SCHEMA


def test_profile_only_and_evidence_admission_errors_identify_exact_contract():
    draft = _draft("jon")
    draft["admissions"][1]["basis"] = "role_profile_instruction"
    draft["admissions"][1]["facts"] = ["F2"]
    errors, _ = validate_advocate(draft, key="jon", strict=True)
    assert any("id='deceived_trust'" in error and ".facts" in error for error in errors)

    draft["admissions"][4]["basis"] = "agreed_fact"
    draft["admissions"][4]["facts"] = []
    errors, _ = validate_advocate(draft, key="jon", strict=True)
    assert any("id='possible_turmoil'" in error and "requires" in error for error in errors)


def test_all_advocate_contracts_keep_stable_ids():
    assert set(ADVOCATES) == {"jon", "tyrion", "daenerys", "grey_worm"}
    for key in ADVOCATES:
        assert validate_advocate(_draft(key), key=key, strict=True)[0] == []
