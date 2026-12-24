from tribunal.comparison import build_comparison, comparison_csv, comparison_report


def _trial(version, mode="mock", verdicts=None, facts=None):
    verdicts = verdicts or {"kant": "JUSTIFIED", "mill": "NOT JUSTIFIED", "arendt": "JUSTIFIED"}
    facts = facts or {"F1": {"citation_frequency": 2}, "F2": {"citation_frequency": 0}}
    judges = {key: {"output": {"verdict": value}} for key, value in verdicts.items()}
    return {
        "execution_version": version,
        "result_mode": mode,
        "trial_id": f"trial-{version}",
        "trial_status": "completed",
        "result": {
            "case_id": "TRB-JS-001",
            "judges": judges,
            "model_routing": {
                "participant_models": {"jon": "mock:a"},
                "distinct_participant_models": 1 if version == "single_llm" else 7,
                "reviewer_model": "mock:reviewer",
                "identity_status": "NOT_APPLICABLE",
            },
        },
        "evidence_trace": {"facts": facts},
        "metrics": {"model_calls": 14, "duration_ms": 10},
    }


def test_compatible_comparison_keeps_judges_separate_and_counts_facts():
    comparison = build_comparison(_trial("single_llm"), _trial("multi_llm"))
    assert comparison["trial_ids"]["version_1"] == "trial-single_llm"
    assert set(comparison["verdict_changes"]) == {"kant", "mill", "arendt"}
    assert comparison["metrics"]["version_1"]["unique_agreed_facts_cited"] == 1
    assert comparison["metrics"]["version_1"]["evidence_coverage"] == 1 / 8


def test_missing_provenance_does_not_claim_comparable_or_fabricate_usage():
    left = _trial("single_llm")
    right = _trial("multi_llm")
    right["result"]["model_routing"].pop("identity_status")
    comparison = build_comparison(left, right)
    assert comparison["comparability"]["status"] == "Insufficient evidence"
    assert comparison["metrics"]["version_1"]["provider_reported_tokens"] is None
    assert comparison["metrics"]["version_1"]["provider_reported_cost"] is None


def test_different_execution_modes_are_not_combined_and_exports_are_safe():
    comparison = build_comparison(_trial("single_llm", "mock"), _trial("multi_llm", "live"))
    assert comparison["comparability"]["status"] in ("Not comparable", "Partially comparable")
    assert "trial-single_llm" in comparison_report(comparison)
    assert "version,trial_id,metric,value,denominator" in comparison_csv(comparison)
