import json

from tribunal.llm import MockClient
from tribunal.pipeline import run_case


class LiveReviewMock(MockClient):
    simulated_review = False
    execution_mode = "live"


def test_standard_pipeline_has_no_semantic_review(tmp_path):
    result = run_case(MockClient(), MockClient(), tmp_path,
                      review_policy="standard_academic")
    assert result["reviewed"] is False
    assert result["semantic_approval"] is False
    assert result["review_provenance"]["type"] == "not_performed"
    assert result["semantic_review_status"] == "not_performed"
    assert json.loads((tmp_path / "results.json").read_text())["semantic_approval"] is False
    assert json.loads((tmp_path / "manifest.json").read_text())["semantic_approval"] is False


def test_enhanced_pipeline_uses_accepted_attempt_reviews(tmp_path):
    result = run_case(LiveReviewMock(), LiveReviewMock(), tmp_path,
                      review_policy="enhanced_semantic_review")
    assert result["semantic_approval"] is True
    assert result["review_provenance"]["semantic_approval"] is True
    assert json.loads((tmp_path / "manifest.json").read_text())["semantic_approval"] is True


def test_synthetic_pipeline_never_approves_semantics(tmp_path):
    result = run_case(MockClient(), MockClient(), tmp_path,
                      review_policy="enhanced_semantic_review")
    assert result["semantic_approval"] is False
    assert result["review_provenance"]["simulated"] is True
