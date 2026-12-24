"""Turn 06C failing-first contract regressions."""
import copy

from tribunal.demo import CURATED_ADVOCATES
from tribunal.llm import MockClient, extract_json
from tribunal.prompts import ADVOCATE_SCHEMA, advocate_system
from tribunal.profiles import ADMISSION_CONCESSIONS, ADVOCATES
from tribunal.validate import MANDATORY_ADMISSION_IDS, validate_advocate


def test_advocate_prompt_and_schema_publish_exact_admission_ids():
    for key, profile in ADVOCATES.items():
        prompt = advocate_system(key, profile)
        assert "profile admission id" in prompt
        for admission_id in MANDATORY_ADMISSION_IDS[key]:
            assert admission_id in prompt


def test_strict_admission_ids_reject_missing_duplicate_unknown_and_malformed():
    for key, draft in CURATED_ADVOCATES.items():
        for mutate in (
            lambda a: a.pop(),
            lambda a: a.__setitem__(0, dict(a[0], id=a[1]["id"])),
            lambda a: a.__setitem__(0, dict(a[0], id="not-a-profile-id")),
            lambda a: a.__setitem__(0, None),
            lambda a: a.__setitem__(0, "malformed"),
        ):
            candidate = copy.deepcopy(draft)
            mutate(candidate["admissions"])
            errors, _ = validate_advocate(candidate, key, strict=True)
            assert errors, (key, candidate["admissions"])


def test_mock_full_profile_response_follows_visible_admission_contract():
    client = MockClient()
    for key, profile in ADVOCATES.items():
        raw = client.complete(advocate_system(key, profile), "CHARGE SHEET")
        output = extract_json(raw)
        errors, _ = validate_advocate(output, key, strict=True)
        assert not errors, (key, errors)


def test_admission_concessions_are_synchronized_with_mandatory_ids():
    """Each published id carries its own concession, drawn from the profile card."""
    assert set(ADMISSION_CONCESSIONS) == set(MANDATORY_ADMISSION_IDS)
    for key, mapping in ADMISSION_CONCESSIONS.items():
        assert tuple(mapping) == MANDATORY_ADMISSION_IDS[key]
        must_admit = ADVOCATES[key]["must_admit"].lower()
        for admission_id, concession in mapping.items():
            assert admission_id in MANDATORY_ADMISSION_IDS[key]
            assert concession.lower().rstrip(".") in must_admit, (key, admission_id)


def test_advocate_prompt_publishes_every_admission_id_with_its_concession():
    for key, profile in ADVOCATES.items():
        prompt = advocate_system(key, profile)
        for admission_id, concession in ADMISSION_CONCESSIONS[key].items():
            assert f"- {admission_id}: {concession}" in prompt, (key, admission_id)
        assert "profile admission id" in prompt
        assert '"id": "one exact profile admission id from the contract above"' in (
            ADVOCATE_SCHEMA
        )


def test_strict_admission_field_rejects_null_string_number_and_object_values():
    """Null and non-list admission fields are rejected without raising."""
    for key, draft in CURATED_ADVOCATES.items():
        for bad_value in (None, "unarmed", 5, {"unarmed": "text"}, True):
            candidate = copy.deepcopy(draft)
            candidate["admissions"] = bad_value
            errors, _ = validate_advocate(candidate, key, strict=True)
            assert errors, (key, bad_value)
        missing = copy.deepcopy(draft)
        missing.pop("admissions")
        errors, _ = validate_advocate(missing, key, strict=True)
        assert errors, key
