"""Turn 03 context-isolation and evidence-traceability regression tests.

Offline mock/scripted clients only; no network, no .env reads.
"""
from __future__ import annotations

import copy
import json
import threading
from pathlib import Path

import pytest

from tribunal.audit import (
    build_evidence_trace, inspect_context_isolation, verify_manifest,
)
from tribunal.facts import FACTS
from tribunal.llm import LLMError, MockClient
from tribunal.pipeline import PipelineError, run_case


class FailingJonClient(MockClient):
    model = "failing-jon"

    def complete(self, system, user, temperature=None):
        if "You are Jon Snow" in system:
            raise LLMError("upstream failure api_key=sk-isolation-secret",
                           category="provider_http_error")
        return super().complete(system, user, temperature)


class ClaimsClient(MockClient):
    """Jon cites an unlabeled prediction and a labeled guess."""

    model = "claims"

    def complete(self, system, user, temperature=None):
        if "You are Jon Snow" in system:
            out = json.loads(super().complete(system, user, temperature))
            out["argument"][0] = {
                "point": "Daenerys would certainly kill everyone after the surrender.",
                "facts": ["F2", "F3"],
            }
            out["argument"][1] = {
                "point": "My guess, based on F1, is that she would have continued.",
                "facts": ["F1"],
            }
            return json.dumps(out)
        return super().complete(system, user, temperature)


def _load(run_dir: Path):
    return (
        json.loads((run_dir / "context.json").read_text(encoding="utf-8")),
        json.loads((run_dir / "results.json").read_text(encoding="utf-8")),
        json.loads((run_dir / "isolation_report.json").read_text(encoding="utf-8")),
    )


def _check(report: dict, cid: str) -> dict:
    return next(c for c in report["checks"] if c["id"] == cid)


def test_context_isolation_report_passes_for_clean_mock_run(tmp_path):
    res = run_case(MockClient(), MockClient(), tmp_path, seed=4, shuffle=True)
    context, results, report = _load(tmp_path)
    assert len(report["checks"]) == 9
    assert report["trial_id"] == res["trial_id"]
    assert report["overall_status"] == "PASS"
    for chk in report["checks"]:
        for key in ("id", "description", "status", "evidence", "call_ids",
                    "failure_explanation"):
            assert key in chk, (key, chk)
        assert chk["status"] == "PASS", chk
        assert chk["failure_explanation"] is None
        assert isinstance(chk["call_ids"], list) and chk["call_ids"]
    assert "does not prove" in report["limitations"].lower()
    assert "internal independence" in report["limitations"].lower() or \
        "internal" in report["limitations"].lower()


def test_isolation_inspector_flags_contaminated_contexts(tmp_path):
    run_case(MockClient(), MockClient(), tmp_path, seed=1, shuffle=True)
    base_context, results, _ = _load(tmp_path)
    order = results["advocate_order_shown_to_judges"]
    assert inspect_context_isolation(
        base_context, results=results, expected_order=order
    )["overall_status"] == "PASS"

    # ISO-01: advocates do not all receive the same charge sheet.
    c = copy.deepcopy(base_context)
    adv_call = next(x for x in c["calls"] if x["stage"] == "advocate")
    adv_call["user_message"] = "tampered charge sheet"
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-01")["status"] == "FAIL"
    assert report["overall_status"] == "FAIL"
    assert _check(report, "ISO-01")["failure_explanation"]

    # ISO-02: one advocate is given a different advocate's profile.
    c = copy.deepcopy(base_context)
    jon = next(x for x in c["calls"] if x["stage"] == "advocate" and x["agent"] == "jon")
    tyrion = next(x for x in c["calls"] if x["stage"] == "advocate" and x["agent"] == "tyrion")
    jon["system_message"] = tyrion["system_message"]
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-02")["status"] == "FAIL"

    # ISO-03: one advocate sees another advocate's actual output.
    c = copy.deepcopy(base_context)
    jon = next(x for x in c["calls"] if x["stage"] == "advocate" and x["agent"] == "jon")
    other_position = results["advocates"]["tyrion"]["output"]["position"]
    jon["user_message"] += "\n" + other_position
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-03")["status"] == "FAIL"

    # ISO-04: judges receive different argument sets/orders.
    c = copy.deepcopy(base_context)
    kant = next(x for x in c["calls"] if x["stage"] == "judge" and x["agent"] == "kant")
    kant["user_message"] += "\nlate addition"
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-04")["status"] == "FAIL"

    # ISO-05: one judge gets another judge's profile.
    c = copy.deepcopy(base_context)
    mill = next(x for x in c["calls"] if x["stage"] == "judge" and x["agent"] == "mill")
    kant_ctx = next(x for x in c["calls"] if x["stage"] == "judge" and x["agent"] == "kant")
    mill["system_message"] = kant_ctx["system_message"]
    mill["prompt_variant"] = kant_ctx["prompt_variant"]
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-05")["status"] == "FAIL"

    # ISO-06: one judge sees another judge's ruling.
    c = copy.deepcopy(base_context)
    arendt = next(x for x in c["calls"] if x["stage"] == "judge" and x["agent"] == "arendt")
    kant_principle = results["judges"]["kant"]["output"]["main_principle"]
    arendt["user_message"] += "\n" + kant_principle
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-06")["status"] == "FAIL"

    # ISO-07: reviewer receives unpermitted/extra context.
    c = copy.deepcopy(base_context)
    review = next(x for x in c["calls"] if x["stage"] == "pack_review")
    review["user_message"] = json.dumps(
        {"assignment": "x", "input": "y", "draft": {}, "extra": "unpermitted ruling"}
    )
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-07")["status"] == "FAIL"

    # ISO-08: previous trial context / wrong trial id reused.
    c = copy.deepcopy(base_context)
    c["calls"][0]["trial_id"] = "trial-from-earlier-run"
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-08")["status"] == "FAIL"
    report = inspect_context_isolation(
        base_context, results=results, expected_order=order,
        previous_trials=[base_context],
    )
    assert _check(report, "ISO-08")["status"] == "FAIL"

    # ISO-09: anonymous ablation prompt contains judge identity.
    c = copy.deepcopy(base_context)
    bare = copy.deepcopy(next(x for x in c["calls"]
                              if x["stage"] == "judge" and x["agent"] == "kant"))
    bare["stage"] = "judge"
    bare["prompt_variant"] = "bare"
    bare["system_message"] = "You are Judge A following Kant."
    bare["call_id"] = "call-synthetic-bare"
    c["calls"].append(bare)
    report = inspect_context_isolation(c, results=results, expected_order=order)
    assert _check(report, "ISO-09")["status"] == "FAIL"


def test_failed_run_isolation_report_does_not_claim_pass(tmp_path):
    with pytest.raises(PipelineError):
        run_case(FailingJonClient(), MockClient(), tmp_path, max_retries=0)
    context = json.loads((tmp_path / "context.json").read_text(encoding="utf-8"))
    report = json.loads((tmp_path / "isolation_report.json").read_text(encoding="utf-8"))
    assert report["overall_status"] in {"FAIL", "UNVERIFIED"}
    assert any(c["status"] in {"FAIL", "UNVERIFIED"} for c in report["checks"])
    assert "limitations" in report
    assert verify_manifest(tmp_path)["ok"] is True
    assert not (tmp_path / "results.json").exists()


def test_evidence_trace_links_facts_arguments_and_judicial_reasons(tmp_path):
    run_case(ClaimsClient(), MockClient(), tmp_path)
    trace = json.loads((tmp_path / "evidence_trace.json").read_text(encoding="utf-8"))
    results = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))

    assert set(trace["facts"]) == {f"F{i}" for i in range(1, 9)}
    for fid, fact in trace["facts"].items():
        assert fact["fact_id"] == fid
        assert fact["original_fact"] == FACTS[fid]
        assert fact["source"]
        for key in ("citing_agents", "referencing_argument_points",
                    "referencing_judicial_reasons", "citation_frequency",
                    "relevant_call_ids"):
            assert key in fact, (fid, key)
        assert fact["citation_frequency"] == (
            len(fact["referencing_argument_points"])
            + len(fact["referencing_judicial_reasons"])
        )
    f2 = trace["facts"]["F2"]
    assert f2["citation_frequency"] > 0
    assert "jon" in f2["citing_agents"] and "kant" in f2["citing_agents"]
    assert f2["relevant_call_ids"]
    assert any(p["agent"] == "jon" for p in f2["referencing_argument_points"])
    assert any(r["agent"] == "kant" for r in f2["referencing_judicial_reasons"])

    # Reverse navigation argument/reason -> evidence.
    jon_entries = [e for e in trace["argument_to_evidence"] if e["agent"] == "jon"]
    assert len(jon_entries) == 3
    point0 = next(e for e in jon_entries if e["point_index"] == 1)
    assert point0["point"] == "Daenerys would certainly kill everyone after the surrender."
    assert point0["evidence_fact_ids"] == ["F2", "F3"]
    assert point0["citation_validity"] == "valid"
    assert point0["semantic_support"] == "unverified"
    assert point0["unsupported_claim_candidate"] is True
    assert point0["deterministic_flags"]
    assert point0["call_id"] == results["advocates"]["jon"]["attempts"][-1]["call_id"]
    assert point0["label_analysis"]["has_explicit_label"] is False
    point1 = next(e for e in jon_entries if e["point_index"] == 2)
    assert point1["point"] == "My guess, based on F1, is that she would have continued."
    assert point1["citation_validity"] == "valid"
    assert point1["semantic_support"] == "unverified"
    assert point1["label_analysis"]["has_explicit_label"] is True
    assert "guess" in point1["label_analysis"]["markers"]

    judge_entries = trace["judicial_reason_to_evidence"]
    assert any(e["agent"] == "kant" and e["evidence_fact_ids"] == ["F2", "F6"]
               for e in judge_entries)
    assert trace["documents"]["advocates"]["jon"]["call_id"] == point0["call_id"]
    assert trace["documents"]["judges"]["kant"]["call_id"] == (
        results["judges"]["kant"]["attempts"][-1]["call_id"]
    )
    assert trace["documents"]["judges"]["kant"]["reasons"][0]["evidence_fact_ids"] == ["F2", "F6"]
    assert "cannot establish semantic support" in trace["limitations"].lower() or \
        "cannot prove semantic" in trace["limitations"].lower()


def test_evidence_trace_distinguishes_invalid_citation_from_unverified_support():
    synthetic = {
        "case_id": "TRB-JS-001",
        "advocates": {
            "jon": {
                "ok": True,
                "attempts": [{"call_id": "call-synthetic-jon"}],
                "output": {
                    "position": "The killing was justified.",
                    "argument": [
                        {"point": "Unsupported identifier claim.", "facts": ["F99"]},
                        {"point": "My guess, based on F1, is that she would continue.",
                         "facts": ["F1"]},
                        {"point": "No citation at all.", "facts": []},
                    ],
                    "strongest_against": {"statement": "x", "answer": "y"},
                    "doubt": "Assumption: F1 is accurate.",
                    "closing": "Closing.",
                },
            }
        },
        "judges": {},
    }
    trace = build_evidence_trace(synthetic, trial_id="trial-synthetic")
    entries = [e for e in trace["argument_to_evidence"] if e["agent"] == "jon"]
    invalid = entries[0]
    assert invalid["citation_validity"] == "invalid"
    assert invalid["semantic_support"] == "unverified"
    assert invalid["unsupported_claim_candidate"] is True
    assert invalid["deterministic_flags"]
    labeled = entries[1]
    assert labeled["citation_validity"] == "valid"
    assert labeled["semantic_support"] == "unverified"
    assert labeled["label_analysis"]["has_explicit_label"] is True
    uncited = entries[2]
    assert uncited["citation_validity"] == "uncited"
    assert uncited["unsupported_claim_candidate"] is True
    assert trace["partial"] is True


def test_evidence_trace_partial_on_failed_run(tmp_path):
    with pytest.raises(PipelineError):
        run_case(FailingJonClient(), MockClient(), tmp_path, max_retries=0)
    trace = json.loads((tmp_path / "evidence_trace.json").read_text(encoding="utf-8"))
    assert set(trace["facts"]) == {f"F{i}" for i in range(1, 9)}
    assert trace["partial"] is True
    assert trace["run_status"] == "failed"
    assert trace["facts"]["F1"]["citation_frequency"] == 3  # 3 valid mock advocates
    blob = json.dumps(trace)
    assert "sk-isolation-secret" not in blob
