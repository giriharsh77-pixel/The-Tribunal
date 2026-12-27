from tribunal.pipeline import _repair_paths


def test_safe_repair_paths_survive_malformed_siblings():
    draft = {"argument": [{"point": "old", "facts": ["F1"]}], "closing": "x"}
    review = {"evidence": [
        {"path": "/argument/0/point", "category": "evidence", "claim": "x",
         "evidence": "F1", "explanation": "bad", "correction": "change"},
        {"path": "/argument/9/point", "category": "evidence", "claim": "x",
         "evidence": "F1", "explanation": "bad", "correction": "change"},
    ], "role": [], "required_output": []}
    assert _repair_paths(draft, review) == ["/argument/0/point"]
