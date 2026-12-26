import json

from tribunal.pipeline import _normalize_review_output, _repair_paths, _validate_review


def test_successful_reviewer_observations_are_not_violations():
    review = {"evidence": ["acceptable; no change needed", "none"],
              "role": [], "required_output": []}
    normalized = _normalize_review_output(review)
    assert normalized["evidence"] == []
    assert _validate_review(normalized)[0] == []


def test_structured_review_finding_validates_and_produces_nested_repair_path():
    draft = {"argument": [{"point": "old", "facts": ["F1"]}], "closing": "keep"}
    review = {"evidence": [{"category": "evidence", "path": "/argument/0/point",
                            "claim": "old", "evidence": "F1", "explanation": "unsupported",
                            "correction": "qualify"}],
              "role": [], "required_output": []}
    assert _validate_review(review)[0] == []
    assert _repair_paths(draft, review) == ["/argument/0/point"]


def test_malformed_or_unactionable_structured_review_fails_closed():
    malformed = {"evidence": [{"category": "evidence", "path": "/closing"}],
                 "role": [], "required_output": []}
    assert _validate_review(malformed)[0]
    assert _repair_paths({"closing": "x"}, malformed) == ["/closing"]
