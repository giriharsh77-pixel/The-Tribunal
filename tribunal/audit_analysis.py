"""Deterministic runtime analysis for Turn 03 audit artifacts.

This module contains no model calls and never fabricates semantics. It inspects
captured call contexts, structured role outputs, provenance and call records to
produce isolation checks, evidence traceability and runtime metrics.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any, Dict, List, Optional

from .facts import CASE_ID, FACTS, SOURCE, render_charge_sheet
from .llm import sanitize_visible_text, sanitize_value
from .profiles import ADVOCATES, JUDGES
from . import prompts
from .provenance import SCHEMA_VERSION, utc_timestamp
from .validate import LABEL_MARKERS, _scan_markers

VALID_VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")
ISO_LIMITATIONS = (
    "This inspection verifies only the captured model-visible context and recorded "
    "provenance for configured information flow. It does not prove internal independence, "
    "hidden provider-side behavior, semantic fairness or correctness of any ruling."
)
TRACE_LIMITATIONS = (
    "Evidence traceability records observed citation links and deterministic leads only. "
    "It cannot establish semantic support or prove that a cited fact supports a claim; "
    "semantic support remains unverified until independent human review. Labels are "
    "preserved where detected, and unsupported-claim candidates are not verdicts."
)

_CERTAINTY_PREDICTION_RE = re.compile(
    r"\b(?:would|could|might|will|may)\b(?:\s+\w+){0,4}\s+"
    r"(?:certainly|likely|probably|surely|inevitably|kill|continue|resist|become)\b",
    re.IGNORECASE,
)


def _unique(items):
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _call_id(record: dict) -> Optional[str]:
    if not isinstance(record, dict):
        return None
    attempts = record.get("attempts")
    if isinstance(attempts, list) and attempts:
        last = attempts[-1] if isinstance(attempts[-1], dict) else {}
        value = last.get("call_id")
        if isinstance(value, str) and value:
            return value
    return None


def _valid_record(record: Any) -> bool:
    return (isinstance(record, dict) and record.get("ok") is True
            and isinstance(record.get("output"), dict))


def _label_analysis(text: str) -> dict:
    low = (text or "").lower()
    markers = [marker for marker in LABEL_MARKERS if marker in low]
    predictive = bool(_CERTAINTY_PREDICTION_RE.search(text or ""))
    return {
        "has_explicit_label": bool(markers),
        "markers": markers,
        "predictive_language": predictive,
    }


def _citation_validity(fact_ids: Any) -> str:
    if not isinstance(fact_ids, list) or not fact_ids:
        return "uncited"
    if any(not isinstance(f, str) or f not in FACTS for f in fact_ids):
        return "invalid"
    return "valid"


def _claim_flags(text: str, fact_ids: Any, validity: str, label: dict) -> List[str]:
    flags: List[str] = []
    if validity == "uncited":
        flags.append("no agreed fact citation supplied")
    elif validity == "invalid":
        bad = [str(f) for f in fact_ids] if isinstance(fact_ids, list) else [str(fact_ids)]
        flags.append("invalid or unknown fact citation: " + ", ".join(bad))
    flags.extend(_scan_markers({"point": text}))
    if label.get("predictive_language") and not label.get("has_explicit_label"):
        flags.append(
            "possible unlabeled prediction or counterfactual: label predictions, assumptions "
            "and what-if alternatives explicitly where they appear"
        )
    return _unique(flags)


def _reverse_entry(agent: str, index: int, text_key: str, text: str, fact_ids: Any,
                   call_id: Optional[str]) -> dict:
    facts_list = fact_ids if isinstance(fact_ids, list) else []
    validity = _citation_validity(facts_list)
    label = _label_analysis(text)
    flags = _claim_flags(text, facts_list, validity, label)
    entry = {
        "agent": agent,
        f"{text_key}": text,
        f"{text_key}_index": index,
        "evidence_fact_ids": list(facts_list),
        "citation_validity": validity,
        "semantic_support": "unverified",
        "semantic_support_note": (
            "Deterministic trace checks fact ids only; it cannot prove the cited fact "
            "semantically supports this claim."
        ),
        "label_analysis": label,
        "deterministic_flags": flags,
        "unsupported_claim_candidate": validity in ("invalid", "uncited") or bool(flags),
        "call_id": call_id,
    }
    return entry


def build_evidence_trace(results: Optional[dict], trial_id: Optional[str] = None,
                         run_status: Optional[str] = None) -> dict:
    """Build bidirectional evidence links from actual structured outputs."""
    results = results if isinstance(results, dict) else {}
    advances = results.get("advocates") if isinstance(results.get("advocates"), dict) else {}
    judges = results.get("judges") if isinstance(results.get("judges"), dict) else {}
    explicit_trial = results.get("trial_id") or results.get("run_id") or trial_id or "unknown"

    facts_index: Dict[str, dict] = {
        fid: {
            "fact_id": fid,
            "original_fact": text,
            "source": SOURCE,
            "citing_agents": [],
            "referencing_argument_points": [],
            "referencing_judicial_reasons": [],
            "citation_frequency": 0,
            "relevant_call_ids": [],
        }
        for fid, text in FACTS.items()
    }
    argument_entries: List[dict] = []
    reason_entries: List[dict] = []
    documents: Dict[str, Dict[str, dict]] = {"advocates": {}, "judges": {}}

    for key, record in advances.items():
        if not _valid_record(record):
            continue
        out = record["output"]
        cid = _call_id(record)
        agent = str(key)
        agent_args = []
        argument = out.get("argument")
        if isinstance(argument, list):
            for idx, point in enumerate(argument, 1):
                if not isinstance(point, dict):
                    continue
                text = str(point.get("point", ""))
                fids = point.get("facts")
                entry = _reverse_entry(agent, idx, "point", text, fids, cid)
                argument_entries.append(entry)
                agent_args.append(dict(entry))
                if isinstance(fids, list):
                    for fid in _unique(fids):
                        if isinstance(fid, str) and fid in facts_index:
                            slot = facts_index[fid]
                            slot["referencing_argument_points"].append({
                                "agent": agent,
                                "point_index": idx,
                                "point": text,
                                "call_id": cid,
                            })
        documents["advocates"][agent] = {
            "agent": agent,
            "name": record.get("name", agent),
            "side": record.get("side"),
            "call_id": cid,
            "position": str(out.get("position", "")),
            "argument": agent_args,
            "strongest_against": out.get("strongest_against"),
            "doubt": out.get("doubt"),
            "closing": out.get("closing"),
        }

    for key, record in judges.items():
        if not _valid_record(record):
            continue
        out = record["output"]
        cid = _call_id(record)
        agent = str(key)
        agent_reasons = []
        reasons = out.get("reasons")
        if isinstance(reasons, list):
            for idx, reason in enumerate(reasons, 1):
                if not isinstance(reason, dict):
                    continue
                text = str(reason.get("reason", ""))
                fids = reason.get("facts")
                entry = _reverse_entry(agent, idx, "reason", text, fids, cid)
                reason_entries.append(entry)
                agent_reasons.append(dict(entry))
                if isinstance(fids, list):
                    for fid in _unique(fids):
                        if isinstance(fid, str) and fid in facts_index:
                            slot = facts_index[fid]
                            slot["referencing_judicial_reasons"].append({
                                "agent": agent,
                                "reason_index": idx,
                                "reason": text,
                                "call_id": cid,
                            })
        documents["judges"][agent] = {
            "agent": agent,
            "name": record.get("name", agent),
            "based_on": record.get("based_on"),
            "call_id": cid,
            "verdict": out.get("verdict"),
            "main_principle": out.get("main_principle"),
            "reasons": agent_reasons,
            "strongest_objection": out.get("strongest_objection"),
            "doubt": out.get("doubt"),
        }

    for slot in facts_index.values():
        args = slot["referencing_argument_points"]
        rsns = slot["referencing_judicial_reasons"]
        slot["citing_agents"] = _unique(
            [x["agent"] for x in args] + [x["agent"] for x in rsns]
        )
        slot["citation_frequency"] = len(args) + len(rsns)
        slot["relevant_call_ids"] = _unique(
            [x.get("call_id") for x in args + rsns if x.get("call_id")]
        )

    all_adv_ok = len(advances) == len(ADVOCATES) and all(
        _valid_record(r) for r in advances.values()
    )
    all_judges_ok = len(judges) == len(JUDGES) and all(
        _valid_record(r) for r in judges.values()
    )
    partial = run_status == "failed" or not (all_adv_ok and all_judges_ok)
    status = run_status or ("completed" if not partial else "partial")
    total_citations = sum(f["citation_frequency"] for f in facts_index.values())
    trace = {
        "schema_version": SCHEMA_VERSION,
        "case_id": results.get("case_id", CASE_ID),
        "trial_id": explicit_trial,
        "run_status": status,
        "partial": partial,
        "facts": facts_index,
        "argument_to_evidence": argument_entries,
        "judicial_reason_to_evidence": reason_entries,
        "documents": documents,
        "summary": {
            "total_citations": total_citations,
            "facts_cited": sum(1 for f in facts_index.values() if f["citation_frequency"] > 0),
            "argument_points": len(argument_entries),
            "judicial_reasons": len(reason_entries),
            "unsupported_claim_candidates": sum(
                1 for e in argument_entries + reason_entries
                if e.get("unsupported_claim_candidate")
            ),
        },
        "limitations": TRACE_LIMITATIONS,
    }
    return sanitize_value(trace)


# ---------------------------------------------------------------------------
# Context isolation checks
# ---------------------------------------------------------------------------

_BARE_IDENTITY_TERMS = (
    "kant", "mill", "arendt", "judge a", "judge b", "judge c", "groundwork",
    "utilitarianism", "on liberty", "on violence", "eichmann", "duty and right",
    "harm and liberty", "power and responsibility", "[role:",
)


def _baseline_visible_text() -> str:
    parts = [render_charge_sheet(), prompts.COMMON_RULES, prompts.ADVOCATE_SCHEMA,
             prompts.JUDGE_SCHEMA, prompts.PACK_REVIEW_SYSTEM]
    for key, profile in ADVOCATES.items():
        parts.append(prompts.advocate_system(key, profile))
    for key, profile in JUDGES.items():
        for variant in prompts.JUDGE_VARIANTS:
            parts.append(prompts.judge_system(key, profile, variant))
    return "\n".join(parts)


_BASELINE_TEXT = _baseline_visible_text()


def _output_fragments(output: Any) -> List[str]:
    """Meaningful public output strings that could leak into another prompt."""
    found: List[str] = []
    if isinstance(output, str):
        text = output.strip()
        if len(text) >= 12 and text not in _BASELINE_TEXT:
            found.append(text)
    elif isinstance(output, dict):
        for value in output.values():
            found.extend(_output_fragments(value))
    elif isinstance(output, (list, tuple)):
        for value in output:
            found.extend(_output_fragments(value))
    return _unique(found)


def _call_text(call: dict) -> str:
    extra = call.get("additional_visible_context")
    extra_text = json.dumps(extra, ensure_ascii=False, sort_keys=True) if extra else ""
    return "\n".join([
        str(call.get("system_message", "")),
        str(call.get("user_message", "")),
        extra_text,
    ])


def _ids(calls: List[dict]) -> List[str]:
    return _unique([str(c.get("call_id")) for c in calls if c.get("call_id")])


def _check(cid: str, description: str, status: str, evidence: dict,
           call_ids: List[str], failure_explanation: Optional[str] = None) -> dict:
    return {
        "id": cid,
        "description": description,
        "status": status,
        "evidence": sanitize_value(evidence),
        "call_ids": _unique(call_ids),
        "failure_explanation": (
            sanitize_visible_text(failure_explanation) if failure_explanation else None
        ),
    }


def _contamination(calls: List[dict], agents: List[str], results_group: dict,
                   stage: str, exclude_self: bool = True) -> Optional[str]:
    valid_outputs = {
        key: rec["output"] for key, rec in results_group.items() if _valid_record(rec)
    }
    for target in agents:
        target_texts = [_call_text(c) for c in calls
                        if c.get("stage") == stage and c.get("agent") == target]
        if not target_texts:
            continue
        combined = "\n".join(target_texts)
        for other, output in valid_outputs.items():
            if exclude_self and other == target:
                continue
            for fragment in _output_fragments(output):
                if fragment in combined:
                    return (
                        f"{target} context contains a public output fragment from "
                        f"{other}: {fragment[:120]!r}."
                    )
    return None


def inspect_context_isolation(context: Optional[dict], results: Optional[dict] = None,
                              expected_order: Optional[List[str]] = None,
                              previous_trials: Optional[List[Any]] = None) -> dict:
    """Deterministically inspect captured contexts and provenance."""
    context = context if isinstance(context, dict) else {}
    results = results if isinstance(results, dict) else {}
    raw_calls = context.get("calls")
    calls = [c for c in raw_calls if isinstance(c, dict)] if isinstance(raw_calls, list) else []
    all_ids = _ids(calls)
    adv_calls = [c for c in calls if c.get("stage") == "advocate"]
    judge_calls = [c for c in calls if c.get("stage") == "judge"]
    review_calls = [c for c in calls if c.get("stage") == "pack_review"]
    standard = (
        results.get("review_policy") == "standard_academic"
        or context.get("review_policy") == "standard_academic"
    )
    adv_ids = _ids(adv_calls)
    judge_ids = _ids(judge_calls)
    review_ids = _ids(review_calls)
    checks: List[dict] = []
    def _input_problems(records, canonical):
        """Check first and repair attempts, without treating repairs as shared input."""
        by_key = {(c.get("agent"), c.get("stage"), c.get("trial_id")): c
                  for c in records if c.get("attempt") == 1}
        problems = []
        for call in records:
            if call.get("user_message") == canonical and call.get("attempt", 1) == 1:
                continue
            if call.get("attempt", 1) == 1:
                problems.append((call, "initial input differs from canonical input"))
                continue
            key = (call.get("agent"), call.get("stage"), call.get("trial_id"))
            parent = by_key.get(key)
            user = call.get("user_message", "")
            if parent is None:
                problems.append((call, "retry has no same-participant canonical parent"))
                continue
            # A provider retry can legitimately resend the original request.
            if user == canonical:
                continue
            expected_prefix = canonical + "\n\nYOUR PREVIOUS DRAFT:\n"
            if not isinstance(user, str) or not user.startswith(expected_prefix):
                problems.append((call, "retry replaced or altered the canonical input"))
                continue
            # The audit record may carry the exact rejected draft and feedback.
            extra = call.get("additional_visible_context") or {}
            previous = extra.get("previous_draft") if isinstance(extra, dict) else None
            feedback = extra.get("validation_errors") if isinstance(extra, dict) else None
            if previous is None or feedback is None:
                problems.append((call, "UNVERIFIED: retry evidence lacks same-participant draft or validation feedback"))
                continue
            from .pipeline import build_retry_message
            expected = build_retry_message(
                canonical, str(previous), [str(item) for item in feedback],
                str(extra.get("repair_strategy", "complete_fallback")),
                extra.get("repair_paths") if isinstance(extra.get("repair_paths"), list) else [],
            )
            if expected != user:
                problems.append((call, "retry draft or correction feedback is not recorded verbatim"))
        return problems

    # ISO-01: all advocates receive the same charge sheet / user prompt.
    seen_adv_agents = {c.get("agent") for c in adv_calls}
    missing_adv = sorted(set(ADVOCATES) - seen_adv_agents)
    if not adv_calls or missing_adv:
        checks.append(_check(
            "ISO-01", "All advocates receive the same shared charge sheet and no extra visible input.",
            "UNVERIFIED", {"advocate_call_count": len(adv_calls), "missing_agents": missing_adv},
            adv_ids or all_ids,
            "Captured context is missing one or more advocate calls, so a common charge sheet cannot be verified.",
        ))
    else:
        expected_user = prompts.advocate_user()
        bad = _input_problems(adv_calls, expected_user)
        if bad and all("UNVERIFIED:" in reason for _, reason in bad):
            status = "UNVERIFIED"
        elif bad:
            status = "FAIL"
        else:
            status = None
        if bad:
            checks.append(_check(
                "ISO-01", "All advocates receive the same shared charge sheet and no extra visible input.",
                status, {
                    "expected_charge_sheet_hash": _sha256(expected_user),
                    "mismatched_calls": [c.get("call_id") for c, _ in bad],
                    "mismatched_agents": _unique([c.get("agent") for c, _ in bad]),
                    "problems": [reason for _, reason in bad],
                },
                adv_ids,
                "One or more advocate user prompts differ from the shared charge-sheet prompt.",
            ))
        else:
            checks.append(_check(
                "ISO-01", "All advocates receive the same shared charge sheet and no extra visible input.",
                "PASS", {
                    "advocate_calls": len(adv_calls),
                    "shared_user_prompt_sha256": _sha256(expected_user),
                }, adv_ids,
            ))

    # ISO-02: each advocate receives only its own profile prompt.
    if not adv_calls or missing_adv:
        checks.append(_check(
            "ISO-02", "Each advocate receives only its own assigned profile and role prompt.",
            "UNVERIFIED", {"advocate_call_count": len(adv_calls), "missing_agents": missing_adv},
            adv_ids or all_ids,
            "Captured context is missing one or more advocate calls, so per-profile isolation cannot be verified.",
        ))
    else:
        bad = []
        for call in adv_calls:
            key = call.get("agent")
            profile = ADVOCATES.get(key)
            expected = prompts.advocate_system(key, profile) if profile else None
            if expected is None or call.get("system_message") != expected:
                bad.append(call)
        if bad:
            checks.append(_check(
                "ISO-02", "Each advocate receives only its own assigned profile and role prompt.",
                "FAIL", {"mismatched_agents": _unique([c.get("agent") for c in bad]),
                         "mismatched_calls": [c.get("call_id") for c in bad]},
                adv_ids,
                "An advocate prompt does not match that advocate's own assigned profile.",
            ))
        else:
            checks.append(_check(
                "ISO-02", "Each advocate receives only its own assigned profile and role prompt.",
                "PASS", {"agents": sorted(ADVOCATES), "prompts_verified": len(adv_calls)},
                adv_ids,
            ))

    # ISO-03: no advocate sees another advocate's actual output.
    adv_group = results.get("advocates") if isinstance(results.get("advocates"), dict) else {}
    adv_valid = all(_valid_record(adv_group.get(k)) for k in ADVOCATES)
    contamination = _contamination(adv_calls, list(ADVOCATES), adv_group, "advocate")
    if contamination:
        checks.append(_check(
            "ISO-03", "No advocate sees another advocate's generated output.",
            "FAIL", {"contamination": contamination}, adv_ids, contamination,
        ))
    elif not adv_valid:
        checks.append(_check(
            "ISO-03", "No advocate sees another advocate's generated output.",
            "UNVERIFIED", {"valid_advocates_available": sorted(
                k for k in ADVOCATES if _valid_record(adv_group.get(k))
            )},
            adv_ids or all_ids,
            "Comparable valid advocate outputs are incomplete; cross-advocate exposure cannot be fully verified.",
        ))
    else:
        checks.append(_check(
            "ISO-03", "No advocate sees another advocate's generated output.",
            "PASS", {"advocates_checked": len(ADVOCATES), "other_output_fragments_found": 0},
            adv_ids,
        ))

    # ISO-04: all judges see the same four valid arguments in the same order.
    order = expected_order
    if order is None:
        order = results.get("advocate_order_shown_to_judges")
    order_valid = (
        isinstance(order, list) and len(order) == len(ADVOCATES)
        and set(order) == set(ADVOCATES)
    )
    seen_judge_agents = {c.get("agent") for c in judge_calls}
    missing_judges = sorted(set(JUDGES) - seen_judge_agents)
    if not order_valid or not adv_valid or not judge_calls or missing_judges:
        checks.append(_check(
            "ISO-04", "All judges receive the same four valid arguments in the same recorded order.",
            "UNVERIFIED", {
                "order_valid": order_valid,
                "all_advocates_valid": adv_valid,
                "missing_judges": missing_judges,
            }, judge_ids or adv_ids or all_ids,
            "Complete valid arguments or all judge calls are unavailable, so common ordered input cannot be verified.",
        ))
    else:
        blocks = [
            prompts.render_advocate_output(k, ADVOCATES[k], adv_group[k]["output"])
            for k in order
        ]
        expected_user = prompts.judge_user(blocks)
        bad = _input_problems(judge_calls, expected_user)
        if bad and all("UNVERIFIED:" in reason for _, reason in bad):
            status = "UNVERIFIED"
        elif bad:
            status = "FAIL"
        else:
            status = None
        if bad:
            checks.append(_check(
                "ISO-04", "All judges receive the same four valid arguments in the same recorded order.",
                status, {"order": order, "mismatched_judges": _unique([c.get("agent") for c, _ in bad]),
                         "mismatched_calls": [c.get("call_id") for c, _ in bad],
                         "problems": [reason for _, reason in bad]},
                judge_ids,
                "One or more judge prompts do not match the shared ordered set of four valid arguments.",
            ))
        else:
            checks.append(_check(
                "ISO-04", "All judges receive the same four valid arguments in the same recorded order.",
                "PASS", {"order": order, "shared_user_prompt_sha256": _sha256(expected_user)},
                judge_ids,
            ))

    # ISO-05: each judge gets its own philosophical prompt/profile.
    if not judge_calls or missing_judges:
        checks.append(_check(
            "ISO-05", "Each judge receives its own assigned philosophical profile and prompt variant.",
            "UNVERIFIED", {"judge_call_count": len(judge_calls), "missing_judges": missing_judges},
            judge_ids or adv_ids or all_ids,
            "Captured context is missing one or more judge calls, so per-judge profile isolation cannot be verified.",
        ))
    else:
        bad = []
        for call in judge_calls:
            key = call.get("agent")
            profile = JUDGES.get(key)
            variant = call.get("prompt_variant") or "full"
            try:
                expected = prompts.judge_system(key, profile, variant) if profile else None
            except Exception:
                expected = None
            if expected is None or call.get("system_message") != expected:
                bad.append(call)
        if bad:
            checks.append(_check(
                "ISO-05", "Each judge receives its own assigned philosophical profile and prompt variant.",
                "FAIL", {"mismatched_judges": _unique([c.get("agent") for c in bad]),
                         "mismatched_calls": [c.get("call_id") for c in bad]},
                judge_ids,
                "A judge prompt does not match that judge's own assigned profile and recorded prompt variant.",
            ))
        else:
            checks.append(_check(
                "ISO-05", "Each judge receives its own assigned philosophical profile and prompt variant.",
                "PASS", {"judges": sorted(JUDGES), "prompts_verified": len(judge_calls)},
                judge_ids,
            ))

    # ISO-06: no judge sees another judge's ruling.
    judge_group = results.get("judges") if isinstance(results.get("judges"), dict) else {}
    judges_valid = all(_valid_record(judge_group.get(k)) for k in JUDGES)
    contamination = _contamination(judge_calls, list(JUDGES), judge_group, "judge")
    if contamination:
        checks.append(_check(
            "ISO-06", "No judge sees another judge's ruling or reasoning.",
            "FAIL", {"contamination": contamination}, judge_ids, contamination,
        ))
    elif not judges_valid:
        checks.append(_check(
            "ISO-06", "No judge sees another judge's ruling or reasoning.",
            "UNVERIFIED", {"valid_judges_available": sorted(
                k for k in JUDGES if _valid_record(judge_group.get(k))
            )},
            judge_ids or adv_ids or all_ids,
            "Comparable valid judge rulings are incomplete; cross-judge exposure cannot be fully verified.",
        ))
    else:
        checks.append(_check(
            "ISO-06", "No judge sees another judge's ruling or reasoning.",
            "PASS", {"judges_checked": len(JUDGES), "other_ruling_fragments_found": 0},
            judge_ids,
        ))

    # ISO-07: reviewers receive only assignment, input and draft.
    if not review_calls and standard:
        checks.append(_check(
            "ISO-07", "Reviewer boundary is not applicable to standard academic execution.",
            "NOT_APPLICABLE", {"review_call_count": 0}, all_ids,
            "Standard academic policy intentionally performs no auxiliary semantic review.",
        ))
    elif not review_calls:
        checks.append(_check(
            "ISO-07", "Reviewers receive only the permitted assignment, input and draft fields.",
            "UNVERIFIED", {"review_call_count": 0}, all_ids,
            "No pack-review calls were captured, so reviewer input boundaries cannot be verified.",
        ))
    else:
        bad_reasons = []
        for call in review_calls:
            if call.get("system_message") != prompts.PACK_REVIEW_SYSTEM:
                bad_reasons.append(f"{call.get('call_id')}: reviewer system prompt mismatch")
                continue
            try:
                payload = json.loads(str(call.get("user_message", "")))
            except Exception:
                bad_reasons.append(f"{call.get('call_id')}: reviewer input is not structured JSON")
                continue
            if not isinstance(payload, dict) or set(payload) != {"assignment", "input", "draft"}:
                bad_reasons.append(f"{call.get('call_id')}: reviewer payload keys are not exactly assignment/input/draft")
                continue
            if not isinstance(payload.get("assignment"), str) or not isinstance(payload.get("input"), str):
                bad_reasons.append(f"{call.get('call_id')}: assignment or input field malformed")
            elif not isinstance(payload.get("draft"), dict):
                bad_reasons.append(f"{call.get('call_id')}: draft field malformed")
        if bad_reasons:
            checks.append(_check(
                "ISO-07", "Reviewers receive only the permitted assignment, input and draft fields.",
                "FAIL", {"review_calls": len(review_calls), "problems": bad_reasons},
                review_ids,
                "A reviewer received an unpermitted field or malformed review input.",
            ))
        else:
            checks.append(_check(
                "ISO-07", "Reviewers receive only the permitted assignment, input and draft fields.",
                "PASS", {"review_calls_checked": len(review_calls),
                         "permitted_keys": ["assignment", "input", "draft"]},
                review_ids,
            ))

    # ISO-08: fresh trial identifiers; previous trial contexts not reused.
    trial_id = context.get("trial_id")
    problems = []
    if not isinstance(trial_id, str) or not trial_id.strip():
        problems.append("missing context trial_id")
    if not calls:
        problems.append("no captured calls")
    mismatched_trial = [c.get("call_id") for c in calls if c.get("trial_id") != trial_id]
    if mismatched_trial:
        problems.append("calls reference a different trial_id: " + ", ".join(str(x) for x in mismatched_trial))
    call_ids = [c.get("call_id") for c in calls]
    if any(not isinstance(x, str) or not x for x in call_ids):
        problems.append("one or more calls lack a call_id")
    if len(set(call_ids)) != len(call_ids):
        problems.append("duplicate call_id within trial context")
    prior_tids, prior_cids = set(), set()
    for prior in previous_trials or []:
        if isinstance(prior, dict):
            if isinstance(prior.get("trial_id"), str):
                prior_tids.add(prior["trial_id"])
            prior_calls = prior.get("calls")
            if isinstance(prior_calls, list):
                for c in prior_calls:
                    if isinstance(c, dict) and c.get("call_id"):
                        prior_cids.add(c["call_id"])
            if isinstance(prior.get("call_id"), str):
                prior_cids.add(prior["call_id"])
        elif isinstance(prior, str):
            prior_tids.add(prior)
    if isinstance(trial_id, str) and trial_id in prior_tids:
        problems.append("context reuses a previous trial_id")
    overlap = set(call_ids) & prior_cids
    if overlap:
        problems.append("context reuses previous call ids")
    if problems:
        checks.append(_check(
            "ISO-08", "Trial and call identifiers are fresh; previous trial contexts are not reused.",
            "FAIL", {"trial_id": trial_id, "problems": problems}, all_ids,
            "; ".join(problems),
        ))
    else:
        checks.append(_check(
            "ISO-08", "Trial and call identifiers are fresh; previous trial contexts are not reused.",
            "PASS", {
                "trial_id": trial_id,
                "call_count": len(calls),
                "previous_trials_checked": len(previous_trials or []),
            }, all_ids,
        ))

    # ISO-09: anonymous bare ablation prompt is identity-free.
    bare_templates = []
    static_problem = None
    for key, profile in JUDGES.items():
        try:
            bare_templates.append(prompts.judge_system(key, profile, "bare"))
        except Exception as exc:
            static_problem = f"could not build bare prompt for {key}: {type(exc).__name__}"
            break
    if static_problem is None:
        if len(set(bare_templates)) != 1:
            static_problem = "bare judge prompt differs across judge slots"
        else:
            low = bare_templates[0].lower()
            hits = [term for term in _BARE_IDENTITY_TERMS if term in low]
            if hits:
                static_problem = "bare judge prompt contains identity terms: " + ", ".join(hits)
    captured_bare = [
        c for c in judge_calls if c.get("prompt_variant") == "bare"
    ]
    captured_problem = None
    if static_problem is None:
        for call in captured_bare:
            system = str(call.get("system_message", ""))
            low = system.lower()
            hits = [term for term in _BARE_IDENTITY_TERMS if term in low]
            if hits:
                captured_problem = (
                    f"captured bare judge call {call.get('call_id')} contains identity terms: "
                    + ", ".join(hits)
                )
                break
            if system != bare_templates[0]:
                captured_problem = (
                    f"captured bare judge call {call.get('call_id')} differs from the anonymous prompt"
                )
                break
    bare_ids = _ids(captured_bare) or judge_ids or all_ids
    if static_problem or captured_problem:
        explanation = static_problem or captured_problem
        checks.append(_check(
            "ISO-09", "Anonymous bare ablation prompts contain no judge identity or philosophical profile.",
            "FAIL", {"static_problem": static_problem, "captured_problem": captured_problem,
                     "bare_calls_captured": len(captured_bare)},
            bare_ids, explanation,
        ))
    elif not judge_calls and not calls:
        checks.append(_check(
            "ISO-09", "Anonymous bare ablation prompts contain no judge identity or philosophical profile.",
            "UNVERIFIED", {"bare_calls_captured": 0}, [],
            "No captured calls or judge contexts are available for provenance evidence.",
        ))
    else:
        checks.append(_check(
            "ISO-09", "Anonymous bare ablation prompts contain no judge identity or philosophical profile.",
            "PASS", {
                "bare_prompt_sha256": _sha256(bare_templates[0]),
                "bare_calls_captured": len(captured_bare),
                "identity_terms_found": 0,
            }, bare_ids,
        ))

    statuses = [c["status"] for c in checks]
    if "FAIL" in statuses:
        overall = "FAIL"
    elif "UNVERIFIED" in statuses:
        overall = "UNVERIFIED"
    else:
        overall = "PASS"
    return sanitize_value({
        "schema_version": SCHEMA_VERSION,
        "trial_id": context.get("trial_id"),
        "generated_at": utc_timestamp(),
        "overall_status": overall,
        "checks": checks,
        "limitations": ISO_LIMITATIONS,
    })


def _sha256(text: str) -> str:
    import hashlib
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Runtime metrics
# ---------------------------------------------------------------------------

def _sum_known(values):
    known = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return sum(known) if known else None


def _num(value, default=0.0) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return default


def compute_metrics(call_records: List[dict], isolation_report: Optional[dict],
                    evidence_trace: Optional[dict], total_duration_ms: float,
                    trial_id: Optional[str], pricing: Optional[dict] = None) -> dict:
    """Aggregate actual runtime observations; unknown usage/cost stays unavailable."""
    calls = [c for c in (call_records or []) if isinstance(c, dict)]
    total_duration = _num(total_duration_ms)
    provider_duration = sum(_num(c.get("duration_ms")) for c in calls)
    per_agent: Dict[str, dict] = {}
    tokens_with = tokens_without = 0
    in_vals, out_vals, total_vals = [], [], []

    counts = Counter()
    for call in calls:
        key = call.get("agent") or "unknown"
        slot = per_agent.setdefault(key, {
            "calls": 0, "generation_calls": 0, "review_calls": 0,
            "failed_calls": 0, "validation_failures": 0, "duration_ms": 0.0,
        })
        slot["calls"] += 1
        slot["duration_ms"] += _num(call.get("duration_ms"))
        is_review = call.get("stage") == "pack_review" or call.get("attempt_kind") == "review"
        if is_review:
            slot["review_calls"] += 1
            counts["review_calls"] += 1
        else:
            slot["generation_calls"] += 1
            counts["generation_calls"] += 1
        counts["total_calls"] += 1
        if call.get("attempt_kind") in ("repair", "retry") or (
                isinstance(call.get("attempt"), int) and call.get("attempt") > 1):
            counts["retry_calls"] += 1
        if call.get("attempt_kind") == "repair":
            counts["repair_calls"] += 1
        if call.get("status") != "success":
            counts["failed_calls"] += 1
            slot["failed_calls"] += 1
        if call.get("status") == "provider_error":
            counts["provider_error_calls"] += 1
        if call.get("validation_outcome") in ("validation_failed", "review_failed"):
            counts["validation_failures"] += 1
            slot["validation_failures"] += 1
        if call.get("validation_outcome") == "review_failed" or call.get("review_outcome") == "failed":
            counts["review_failures"] += 1
        if call.get("usage_available") is True:
            tokens_with += 1
            if isinstance(call.get("input_tokens"), int) and not isinstance(call.get("input_tokens"), bool):
                in_vals.append(call["input_tokens"])
            if isinstance(call.get("output_tokens"), int) and not isinstance(call.get("output_tokens"), bool):
                out_vals.append(call["output_tokens"])
            if isinstance(call.get("total_tokens"), int) and not isinstance(call.get("total_tokens"), bool):
                total_vals.append(call["total_tokens"])
        else:
            tokens_without += 1

    for slot in per_agent.values():
        slot["duration_ms"] = float(slot["duration_ms"])
    counts = {
        "total_calls": counts["total_calls"],
        "generation_calls": counts["generation_calls"],
        "review_calls": counts["review_calls"],
        "retry_calls": counts["retry_calls"],
        "repair_calls": counts["repair_calls"],
        "failed_calls": counts["failed_calls"],
        "provider_error_calls": counts["provider_error_calls"],
        "validation_failures": counts["validation_failures"],
        "review_failures": counts["review_failures"],
    }
    token_input = _sum_known(in_vals)
    token_output = _sum_known(out_vals)
    token_total = _sum_known(total_vals)
    tokens = {
        "available": tokens_with > 0,
        "input_tokens": token_input,
        "output_tokens": token_output,
        "total_tokens": token_total,
        "calls_with_usage": tokens_with,
        "calls_without_usage": tokens_without,
        "complete": tokens_with > 0 and tokens_without == 0,
        "note": (
            "Only provider-reported token usage is recorded; calls without usage metadata "
            "are explicitly unavailable and never estimated."
        ),
    }

    cost = {
        "available": False,
        "amount": None,
        "currency": None,
        "complete": False,
        "note": "No explicit pricing configuration was supplied; cost was not estimated.",
    }
    if pricing is not None:
        if not isinstance(pricing, dict):
            raise ValueError("pricing must be a dictionary with input_per_million and output_per_million.")
        try:
            in_rate = float(pricing["input_per_million"])
            out_rate = float(pricing["output_per_million"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("pricing must provide numeric input_per_million and output_per_million.") from exc
        if isinstance(pricing.get("input_per_million"), bool) or isinstance(pricing.get("output_per_million"), bool):
            raise ValueError("pricing rates must be numbers, not booleans.")
        if in_rate < 0 or out_rate < 0:
            raise ValueError("pricing rates must be non-negative.")
        currency = pricing.get("currency")
        if tokens_with > 0:
            amount = ((token_input or 0) * in_rate + (token_output or 0) * out_rate) / 1_000_000
            cost = {
                "available": True,
                "amount": amount,
                "currency": currency if isinstance(currency, str) and currency.strip() else None,
                "complete": tokens_without == 0 and token_input is not None and token_output is not None,
                "input_per_million": in_rate,
                "output_per_million": out_rate,
                "note": (
                    "Estimated only from provider-reported usage and explicit operator pricing; "
                    "calls without usage are excluded and make the estimate incomplete."
                ),
            }
        else:
            cost = {
                "available": False,
                "amount": None,
                "currency": currency if isinstance(currency, str) else None,
                "complete": False,
                "input_per_million": in_rate,
                "output_per_million": out_rate,
                "note": "Pricing was supplied, but no provider-reported token usage is available.",
            }

    trace = evidence_trace if isinstance(evidence_trace, dict) else {}
    summary = trace.get("summary") if isinstance(trace.get("summary"), dict) else {}
    trace_facts = trace.get("facts") if isinstance(trace.get("facts"), dict) else {}
    total_citations = summary.get("total_citations")
    if not isinstance(total_citations, int):
        total_citations = sum(
            f.get("citation_frequency", 0) for f in trace_facts.values()
            if isinstance(f, dict) and isinstance(f.get("citation_frequency"), int)
        )
    citations = {
        "total": total_citations,
        "facts_cited": summary.get("facts_cited", sum(
            1 for f in trace_facts.values()
            if isinstance(f, dict) and f.get("citation_frequency", 0) > 0
        )),
        "argument_points": summary.get("argument_points", len(trace.get("argument_to_evidence", [])))
        if isinstance(trace.get("argument_to_evidence"), list) else summary.get("argument_points"),
        "judicial_reasons": summary.get("judicial_reasons", len(trace.get("judicial_reason_to_evidence", [])))
        if isinstance(trace.get("judicial_reason_to_evidence"), list) else summary.get("judicial_reasons"),
        "unsupported_claim_candidates": summary.get("unsupported_claim_candidates"),
    }
    iso = isolation_report if isinstance(isolation_report, dict) else {}
    iso_checks = iso.get("checks") if isinstance(iso.get("checks"), list) else []
    isolation = {
        "overall": iso.get("overall_status"),
        "checks_total": len(iso_checks),
        "checks_failed": sum(1 for c in iso_checks if isinstance(c, dict) and c.get("status") == "FAIL"),
        "checks_unverified": sum(1 for c in iso_checks if isinstance(c, dict) and c.get("status") == "UNVERIFIED"),
    }
    return sanitize_value({
        "schema_version": SCHEMA_VERSION,
        "trial_id": trial_id,
        "generated_at": utc_timestamp(),
        "total_duration_ms": total_duration,
        "provider_calls_duration_ms": float(provider_duration),
        "application_overhead_ms": max(0.0, total_duration - float(provider_duration)),
        "timing_note": (
            "total_duration_ms measures wall-clock execution; provider_calls_duration_ms sums "
            "monotonic per-call durations; application_overhead_ms is their difference and "
            "includes orchestration, validation, review and filesystem work."
        ),
        "counts": counts,
        "per_agent": per_agent,
        "tokens": tokens,
        "cost": cost,
        "citations": citations,
        "isolation": isolation,
    })
