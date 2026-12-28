from tribunal.pipeline import _review_contract_errors
from tribunal.prompts import PACK_REVIEW_SYSTEM, PROMPT_VERSION


def test_reviewer_contract_rejects_invented_schema_and_transport_claims():
    draft = {"strongest_against": {"statement": "s", "answer": "a"}, "closing": "x"}
    review = {"evidence": [{"path": "/strongest_against/facts",
                            "explanation": "required field missing"}],
              "role": [], "required_output": []}
    errors = _review_contract_errors(draft, review)
    assert errors and "strongest_against.facts" in errors[0]
    assert "already passed deterministic structural validation" in PACK_REVIEW_SYSTEM
    assert PROMPT_VERSION == "turn-10j1-v1"


def test_semantic_findings_are_not_removed_by_contract_checks():
    draft = {"closing": "x"}
    review = {"evidence": [{"path": "/closing", "explanation": "unsupported evidence"}],
              "role": [], "required_output": []}
    assert _review_contract_errors(draft, review) == []


def test_trailing_sentence_semantic_criticism_is_not_transport_error():
    draft = {"closing": "A trailing sentence predicts an outcome."}
    review = {"evidence": [{"path": "/closing",
                            "explanation": "The trailing sentence makes an unsupported prediction."}],
              "role": [], "required_output": []}
    assert _review_contract_errors(draft, review) == []


def test_observed_transport_finding_is_detected_from_full_context():
    finding = {
        "category": "missing_field", "path": "/",
        "claim": "The draft output was not a single valid JSON object; extra data appeared after the closing brace.",
        "evidence": "The previous response failed JSON parsing with Extra data: line 3 column 1 (char 11383).",
        "explanation": "The final output must be exactly one complete JSON object with no wrapper, aliases, markdown, commentary, or trailing data.",
        "correction": "regenerate",
    }
    assert _review_contract_errors({"closing": "x"}, {"evidence": [finding]})
