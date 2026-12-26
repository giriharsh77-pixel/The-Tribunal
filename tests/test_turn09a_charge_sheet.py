import json

from tribunal.charge_sheet import (official_charge_sheet, parse_json_no_duplicates,
                                   submission_record, validate_charge_sheet)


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
        parse_json_no_duplicates(duplicate)
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate key accepted")
    try:
        parse_json_no_duplicates('{"nested":{"x":1,"x":2}}')
    except ValueError:
        pass
    else:
        raise AssertionError("nested duplicate key accepted")
    record = submission_record(official_charge_sheet(), "official")
    assert record["charge_sheet_sha256"]
    assert record["validation_status"] == "valid"


def test_boolean_schema_version_is_rejected_and_submission_ids_are_unique():
    sheet = official_charge_sheet()
    sheet["schema_version"] = True
    assert not validate_charge_sheet(sheet)[0]
    sheet = official_charge_sheet()
    assert submission_record(sheet, "official")["submission_id"] != submission_record(
        sheet, "official")["submission_id"]
