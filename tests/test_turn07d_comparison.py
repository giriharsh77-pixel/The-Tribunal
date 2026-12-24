import json

from tribunal.cli import main
from tribunal.comparison import build_comparison, comparison_csv, comparison_report
from tribunal.routing import PARTICIPANTS


def _trial(version, mode="mock", verdicts=None, facts=None):
    verdicts = verdicts or {"kant": "JUSTIFIED", "mill": "NOT JUSTIFIED", "arendt": "JUSTIFIED"}
    facts = facts or {f"F{i}": {"citation_frequency": 2 if i == 1 else 0} for i in range(1, 9)}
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
                "execution_version": version,
                "participant_models": {
                    participant: ("mock:a" if version == "single_llm" else f"mock:{participant}")
                    for participant in PARTICIPANTS
                },
                "distinct_participant_models": 1 if version == "single_llm" else 7,
                "distinct_requested_participant_models": 1 if version == "single_llm" else 7,
                "distinct_verified_participant_models": 0,
                "reviewer_model": "mock:reviewer",
                "identity_aggregate_status": "NOT_APPLICABLE",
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
    right["result"]["model_routing"].pop("identity_aggregate_status")
    comparison = build_comparison(left, right)
    assert comparison["comparability"]["status"] == "Insufficient evidence"
    assert comparison["metrics"]["version_1"]["provider_reported_tokens"] is None
    assert comparison["metrics"]["version_1"]["provider_reported_cost"] is None


def test_different_execution_modes_are_not_combined_and_exports_are_safe():
    comparison = build_comparison(_trial("single_llm", "mock"), _trial("multi_llm", "live"))
    assert comparison["comparability"]["status"] in ("Not comparable", "Partially comparable")
    assert "trial-single_llm" in comparison_report(comparison)
    assert "version,trial_id,metric,value,denominator" in comparison_csv(comparison)


def _load_cli_trial(root, version):
    run_dir = next((root / version).iterdir())
    result = json.loads((run_dir / "results.json").read_text())
    return {
        "result": result,
        "trial_id": result["trial_id"],
        "trial_status": "completed",
        "result_mode": result["execution_mode"],
        "audit_artifacts": {
            name: (run_dir / name).read_bytes()
            for name in ("metrics.json", "manifest.json", "evidence_trace.json")
        },
    }


def test_actual_routed_cli_outputs_supply_canonical_contract(tmp_path):
    single = tmp_path / "single"
    multi = tmp_path / "multi"
    assert main(["run", "--provider", "mock", "--execution-version", "single_llm",
                 "--model", "mock:single", "--out", str(single)]) == 0
    # CLI accepts each model option/value as separate arguments.
    flattened = ["run", "--provider", "mock", "--execution-version", "multi_llm",
                 "--reviewer-model", "mock:reviewer", "--out", str(multi)]
    for participant in PARTICIPANTS:
        flattened.extend([f"--model-{participant}", f"mock:{participant}"])
    assert main(flattened) == 0
    comparison = build_comparison(_load_cli_trial(tmp_path, "single"),
                                  _load_cli_trial(tmp_path, "multi"))
    assert comparison["metrics"]["version_1"]["requested_participant_model_count"] == 1
    assert comparison["metrics"]["version_2"]["requested_participant_model_count"] == 7
    assert comparison["metrics"]["version_2"]["assigned_participant_model_count"] == 7
    assert comparison["metrics"]["version_2"]["model_calls"] == 14
    assert comparison["metrics"]["version_2"]["fact_citation_frequency"]["F1"] > 0
    assert comparison["comparability"]["conditions"]["version_2"]["advocate_order"]
