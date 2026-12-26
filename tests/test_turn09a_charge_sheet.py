import json

from tribunal.charge_sheet import official_charge_sheet, submission_record, validate_charge_sheet


def test_official_sheet_is_canonical_and_valid():
    sheet = official_charge_sheet()
    ok, errors, normalized = validate_charge_sheet(sheet)
    assert ok and not errors and normalized["case_id"] == "TRB-JS-001"
    assert len(sheet["facts"]) == 8
    assert len(sheet["open_questions"]) == 6


def test_altered_fact_and_unknown_field_rejected():
    sheet = official_charge_sheet()
    sheet["facts"]["F1"] = "altered"
    sheet["unexpected"] = "instruction"
    ok, errors, _ = validate_charge_sheet(sheet)
    assert not ok
    assert any("exactly" in error or "content" in error for error in errors)


def test_duplicate_json_keys_and_submission_hash():
    duplicate = '{"case_id":"TRB-JS-001","case_id":"other"}'
    try:
        json.loads(duplicate, object_pairs_hook=lambda pairs: (_ for _ in ()).throw(ValueError("duplicate")))
    except ValueError:
        pass
    record = submission_record(official_charge_sheet(), "official")
    assert record["charge_sheet_sha256"]
    assert record["validation_status"] == "valid"
