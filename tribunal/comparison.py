"""Controlled, descriptive comparison of one Version 1 and one Version 2 trial.

This module is deliberately deterministic and side-effect free. It only reports
fields present in the supplied result/audit records; missing measurements remain
``None`` and are never imputed.
"""
from __future__ import annotations

import csv
import io
import json
from collections import Counter
from typing import Any

from .facts import CASE_ID, FACTS
from .routing import PARTICIPANTS, canonical_model_identity

VERSIONS = ("single_llm", "multi_llm")
JUDGES = ("kant", "mill", "arendt")
COMPARISON_SCHEMA_VERSION = 1


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _routing(record: dict) -> dict:
    result = _dict(record.get("result", record))
    return _dict(result.get("model_routing"))


def _mode(record: dict) -> str | None:
    return record.get("result_mode") or _dict(record.get("result", record)).get("execution_mode")


def _trial_id(record: dict) -> str | None:
    return record.get("trial_id") or _dict(record.get("result", record)).get("trial_id")


def _metrics(record: dict) -> dict:
    metrics = record.get("metrics")
    if isinstance(metrics, dict):
        return metrics
    artifacts = _dict(record.get("audit_artifacts"))
    raw = artifacts.get("metrics.json")
    if isinstance(raw, bytes):
        try:
            parsed = json.loads(raw.decode("utf-8"))
            return _dict(parsed)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}
    return {}


def _manifest(record: dict) -> dict:
    raw = _dict(record.get("audit_artifacts")).get("manifest.json")
    if isinstance(raw, bytes):
        try:
            return _dict(json.loads(raw.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}
    return _dict(record.get("manifest"))


def _trace(record: dict) -> dict:
    trace = record.get("evidence_trace")
    if isinstance(trace, dict):
        return trace
    artifacts = _dict(record.get("audit_artifacts"))
    raw = artifacts.get("evidence_trace.json")
    if isinstance(raw, bytes):
        try:
            return _dict(json.loads(raw.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}
    return {}


def _status(record: dict) -> str:
    return str(record.get("trial_status") or _dict(record.get("result", record)).get("status") or "unknown")


def _identity(routing: dict) -> str:
    value = routing.get("identity_aggregate_status") or routing.get("identity_status") or routing.get("model_identity_status")
    return str(value) if value else "insufficient evidence"


def _conditions(record: dict) -> dict:
    result = _dict(record.get("result", record))
    routing = _routing(record)
    provenance = _dict(result.get("provenance"))
    manifest = _manifest(record)
    return {
        "case_id": result.get("case_id"),
        "charge_sheet_id": result.get("charge_sheet_id"),
        "prompt_version": result.get("prompt_version") or routing.get("prompt_version") or provenance.get("prompt_version") or manifest.get("prompt_version"),
        "participant_profiles": result.get("participant_profiles") or provenance.get("participant_profiles") or manifest.get("profile_hashes"),
        "evidence_configuration": result.get("evidence_configuration") or provenance.get("evidence_configuration"),
        "reviewer_model": routing.get("reviewer_model"),
        "generation_settings": result.get("generation_settings") or provenance.get("generation_settings") or manifest.get("generation_settings"),
        "advocate_order": result.get("advocate_order_shown_to_judges") or result.get("advocate_order") or manifest.get("advocate_order_shown_to_judges"),
        "execution_mode": _mode(record),
        "validation_policy": result.get("validation_policy") or provenance.get("validation_policy"),
        "review_policy": result.get("review_policy") or provenance.get("review_policy"),
        "seed": result.get("seed", provenance.get("seed", manifest.get("seed"))),
        "participant_models": routing.get("participant_models"),
        "model_identity": _identity(routing),
    }


def _comparability(left: dict, right: dict) -> dict:
    a, b = _conditions(left), _conditions(right)
    required = ("case_id", "prompt_version", "participant_profiles", "evidence_configuration",
                "reviewer_model", "generation_settings", "advocate_order", "validation_policy",
                "review_policy", "seed")
    missing = [key for key in required if a.get(key) is None or b.get(key) is None]
    differences = [key for key in required if a.get(key) is not None and b.get(key) is not None
                   and a.get(key) != b.get(key)]
    if a.get("case_id") not in (None, CASE_ID) or b.get("case_id") not in (None, CASE_ID):
        differences.append("case_id")
    modes = {a.get("execution_mode"), b.get("execution_mode")}
    if "mock" in modes and len(modes) > 1:
        differences.append("execution_mode")
    identity_missing = a["model_identity"] == "insufficient evidence" or b["model_identity"] == "insufficient evidence"
    for record, expected in ((left, "single_llm"), (right, "multi_llm")):
        result = _dict(record.get("result", record))
        routing = _routing(record)
        assignments = routing.get("participant_models")
        canonical = [canonical_model_identity(assignments.get(slot)) for slot in PARTICIPANTS] if isinstance(assignments, dict) else []
        if result.get("model_routing", {}).get("execution_version") != expected or len(canonical) != len(PARTICIPANTS) or not all(canonical):
            differences.append("participant_assignments")
        elif expected == "single_llm" and len(set(canonical)) != 1:
            differences.append("participant_assignments")
        elif expected == "multi_llm" and len(set(canonical)) != len(PARTICIPANTS):
            differences.append("participant_assignments")
        if _status(record).lower() != "completed":
            differences.append("trial_status")
        if _identity(routing) in ("FAILED", "UNVERIFIED"):
            differences.append("model_identity")
    if differences:
        level = "Not comparable"
    elif missing or identity_missing:
        level = "Insufficient evidence"
    elif a.get("execution_mode") != b.get("execution_mode"):
        level = "Partially comparable"
    else:
        level = "Comparable"
    return {"status": level, "missing": missing, "differences": sorted(set(differences)),
            "conditions": {"version_1": a, "version_2": b}}


def _citation_metrics(record: dict) -> dict:
    trace = _trace(record)
    facts = _dict(trace.get("facts"))
    frequencies = {fid: facts[fid].get("citation_frequency") for fid in FACTS
                   if isinstance(facts.get(fid), dict) and isinstance(facts[fid].get("citation_frequency"), int)}
    cited = [fid for fid, count in frequencies.items() if count > 0]
    complete = len(frequencies) == len(FACTS)
    return {"frequency": frequencies, "unique_agreed_facts": len(cited) if frequencies else None,
            "total_citations": sum(frequencies.values()) if frequencies else None,
            "evidence_coverage": (len(cited) / len(FACTS)) if complete else None,
            "trace_complete": complete}


def _verdicts(record: dict) -> dict:
    result = _dict(record.get("result", record))
    judges = _dict(result.get("judges"))
    return {key: _dict(judges.get(key)).get("output", {}).get("verdict")
            for key in JUDGES}


def _metric_summary(record: dict) -> dict:
    metrics = _metrics(record)
    trace = _citation_metrics(record)
    result = _dict(record.get("result", record))
    attempts = metrics.get("validation_attempts", result.get("validation_attempts"))
    reviews = metrics.get("review_attempts", result.get("review_attempts"))
    retries = metrics.get("corrective_retries", result.get("corrective_retries"))
    routing = _routing(record)
    counts = _dict(metrics.get("counts"))
    return {
        "requested_participant_model_count": routing.get("distinct_requested_participant_models"),
        "assigned_participant_model_count": len(routing.get("participant_models", {})) if isinstance(routing.get("participant_models"), dict) else None,
        "verified_distinct_model_count": routing.get("distinct_verified_participant_models"),
        "participant_models": _routing(record).get("participant_models"),
        "verdicts": _verdicts(record),
        "fact_citation_frequency": trace["frequency"],
        "unique_agreed_facts_cited": trace["unique_agreed_facts"],
        "evidence_coverage": trace["evidence_coverage"],
        "validation_attempts": attempts if attempts is not None else counts.get("validation_failures"),
        "review_attempts": reviews if reviews is not None else counts.get("review_calls"),
        "corrective_retries": retries if retries is not None else counts.get("retry_calls"),
        "provider_failures": metrics.get("provider_failures", counts.get("provider_error_calls")),
        "model_calls": metrics.get("model_calls") or metrics.get("total_model_calls") or counts.get("total_calls"),
        "outbound_http_requests": metrics.get("outbound_http_requests"),
        "execution_duration_ms": metrics.get("duration_ms") or metrics.get("total_duration_ms"),
        "provider_reported_tokens": metrics.get("tokens") if metrics.get("token_source") == "provider" else None,
        "provider_reported_cost": metrics.get("cost") if metrics.get("cost_source") == "provider" else None,
        "context_isolation_status": result.get("context_isolation_status"),
        "model_identity_status": _identity(_routing(record)),
        "advocate_order": _conditions(record).get("advocate_order"),
        "evidence_trace_complete": trace["trace_complete"],
    }


def build_comparison(version_1: dict, version_2: dict) -> dict:
    """Build a sanitized descriptive comparison; never merges judicial verdicts."""
    records = {"version_1": version_1, "version_2": version_2}
    comparable = _comparability(version_1, version_2)
    metrics = {key: _metric_summary(value) for key, value in records.items()}
    verdict_changes = {judge: {"version_1": metrics["version_1"]["verdicts"].get(judge),
                               "version_2": metrics["version_2"]["verdicts"].get(judge),
                               "changed": metrics["version_1"]["verdicts"].get(judge) is not None
                               and metrics["version_2"]["verdicts"].get(judge) is not None
                               and metrics["version_1"]["verdicts"].get(judge) != metrics["version_2"]["verdicts"].get(judge)}
                      for judge in JUDGES}
    return {
        "schema_version": COMPARISON_SCHEMA_VERSION,
        "comparison_type": "controlled_cross_version_descriptive",
        "trial_ids": {"version_1": _trial_id(version_1), "version_2": _trial_id(version_2)},
        "execution_versions": {"version_1": "single_llm", "version_2": "multi_llm"},
        "execution_modes": {"version_1": _mode(version_1), "version_2": _mode(version_2)},
        "statuses": {"version_1": _status(version_1), "version_2": _status(version_2)},
        "comparability": comparable,
        "metrics": metrics,
        "verdict_changes": verdict_changes,
        "limitations": [
            "One pair of executions is descriptive evidence only.",
            "No causal, quality, significance, or generalization claim is made.",
            "Missing provider-reported usage and cost remain unavailable.",
        ],
    }


def comparison_csv(comparison: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["version", "trial_id", "metric", "value", "denominator"])
    for version, metrics in _dict(comparison.get("metrics")).items():
        for metric, value in metrics.items():
            if metric == "verdicts" or value is None:
                continue
            denominator = len(FACTS) if metric == "unique_agreed_facts_cited" else ""
            writer.writerow([version, _dict(comparison.get("trial_ids")).get(version), metric,
                             json.dumps(value, sort_keys=True), denominator])
    return out.getvalue()


def comparison_report(comparison: dict) -> str:
    comp = _dict(comparison.get("comparability"))
    lines = ["# Controlled Cross-Version Comparison", "",
             f"Comparability: **{comp.get('status', 'Insufficient evidence')}**", "",
             "## Trials"]
    for version, trial_id in _dict(comparison.get("trial_ids")).items():
        lines.append(f"- {version}: `{trial_id or 'unavailable'}`")
    lines += ["", "## Judicial verdicts (separate)", ""]
    for judge, values in _dict(comparison.get("verdict_changes")).items():
        lines.append(f"- {judge}: Version 1 `{values.get('version_1') or 'unavailable'}`; "
                     f"Version 2 `{values.get('version_2') or 'unavailable'}`; "
                     f"changed: `{values.get('changed')}`")
    lines += ["", "## Limitations", ""]
    lines.extend(f"- {item}" for item in comparison.get("limitations", []))
    return "\n".join(lines) + "\n"
