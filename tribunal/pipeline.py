"""Orchestration: advocates (independent) -> judges (independent). Verdicts are never merged."""
from __future__ import annotations

import json
import random
import time
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from . import prompts
from .audit import TrialAudit, provider_name
from .safeguards import ExecutionLimits, MAX_BOUNDED_RETRIES
from .llm import (
    LLMError,
    extract_json,
    invoke_client,
    sanitize_error_text,
    sanitize_value,
    sanitize_visible_text,
)
from .profiles import ADVOCATES, JUDGES
from .provenance import (
    SCHEMA_VERSION,
    client_snapshot,
    execution_mode,
    judge_prompt_hashes,
    prompt_digest,
    utc_timestamp,
)
from .routing import assignment_from_clients, participant_models_for, requested_model
from .validate import normalize_judge_questions, validate_advocate, validate_judge


class PipelineError(RuntimeError):
    pass


def _validate_retry_count(max_retries: int) -> None:
    if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
        raise ValueError("max_retries must be an integer >= 0.")
    if max_retries > MAX_BOUNDED_RETRIES:
        raise ValueError(
            f"max_retries must be bounded to <= {MAX_BOUNDED_RETRIES}."
        )


def _is_simulated_review_client(client) -> bool:
    """Synthetic/mock review clients simulate the review gate; never semantic approval."""
    explicit = getattr(client, "simulated_review", None)
    if isinstance(explicit, bool):
        return explicit
    try:
        return execution_mode(client) == "mock"
    except Exception:
        return False


def _error_category(exc: BaseException) -> str:
    if isinstance(exc, LLMError):
        raw = getattr(exc, "category", None) or "provider_error"
        cleaned = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in str(raw).lower())
        cleaned = cleaned.strip("_")
        return cleaned[:60] or "provider_error"
    text = str(exc).lower()
    if "failed validation" in text or "failed asset pack review" in text:
        return "validation_rejection"
    if isinstance(exc, PipelineError):
        return "pipeline_error"
    return "runtime_error"


def _attempt_base(attempt_no: int, *, stage: str, agent: Optional[str],
                  trial: Optional[str], timestamp: str) -> dict:
    return {
        "attempt": attempt_no,
        "agent": agent,
        "trial": trial,
        "stage": stage,
        "timestamp": timestamp,
    }


def _call_attempt_kind(stage: str, attempt_no: int) -> str:
    if stage == "pack_review":
        return "review"
    return "generation" if attempt_no == 1 else "repair"


def build_retry_message(user: str, previous_draft: str, feedback: list,
                        repair_strategy: str = "complete_fallback",
                        repair_paths: Optional[list] = None) -> str:
    """Build the exact non-model-visible retry message used by the pipeline."""
    paths = repair_paths or []
    use_targeted = repair_strategy == "targeted" and bool(paths)
    instruction = (
        "Resolve every identified problem within each affected field. Check the rest of "
        "that field for the same evidence errors. Return only a JSON object mapping "
        "exactly these paths to their corrected values: " + json.dumps(paths)
        if use_targeted else
        "Return a complete corrected JSON object. Preserve unaffected fields, admissions, "
        "citations, objections and doubts; change only what the findings require."
    )
    return (
        user + "\n\nYOUR PREVIOUS DRAFT:\n" + previous_draft
        + "\n\nYOUR PREVIOUS ANSWER WAS REJECTED FOR THESE REASONS:\n- "
        + "\n- ".join(feedback)
        + "\nEarlier findings are reminders: retain corrections already made.\n" + instruction
    )


def _usage_available(usage: Optional[dict]) -> bool:
    if not isinstance(usage, dict):
        return False
    return any(isinstance(usage.get(k), int) and not isinstance(usage.get(k), bool)
               for k in ("input_tokens", "output_tokens", "total_tokens"))


def _append_call_log(audit: TrialAudit, *, client, call_id: str, agent: Optional[str],
                     stage: str, attempt_no: int, started_at: str, ended_at: str,
                     duration_ms: float, status: str, validation_outcome: str,
                     review_outcome: Optional[str], retry_status: Optional[str],
                     error_category: Optional[str], output_text: Optional[str],
                     observer, parent_call_id: Optional[str],
                     review_call_ids: Optional[List[str]]) -> None:
    usage = getattr(observer, "usage", None) if observer is not None else None
    available = _usage_available(usage)
    # Role-based routing records the participant's assigned model as the requested
    # model; unrouted clients keep their configured model.
    expected = getattr(observer, "expected_model", None) if observer is not None else None
    requested = str(expected) if expected else str(getattr(client, "model", "?"))
    record = {
        "call_id": call_id,
        "trial_id": audit.trial_id,
        "agent": agent,
        "stage": stage,
        "attempt": attempt_no,
        "attempt_kind": _call_attempt_kind(stage, attempt_no),
        "requested_model": requested,
        "responding_model": getattr(observer, "responding_model", None),
        "model_identity": getattr(observer, "model_identity", None),
        "model_selection": getattr(client, "model_selection", "configured"),
        "parent_call_id": parent_call_id,
        "started_at": started_at,
        "ended_at": ended_at,
        "duration_ms": round(max(0.0, float(duration_ms)), 3),
        "model": requested,
        "provider": provider_name(client),
        "execution_mode": execution_mode(client),
        "status": status,
        "validation_outcome": validation_outcome,
        "review_outcome": review_outcome,
        "retry_status": retry_status,
        "error_category": error_category,
        "usage_available": available,
        "input_tokens": usage.get("input_tokens") if available else None,
        "output_tokens": usage.get("output_tokens") if available else None,
        "total_tokens": usage.get("total_tokens") if available else None,
        "output_text": sanitize_visible_text(output_text) if output_text is not None else None,
        "review_call_ids": (
            [call_id] + list(review_call_ids or [])
            if stage != "pack_review" else list(review_call_ids or [])
        ),
    }
    audit.append_call_log(record)


def _repair_field(draft, path):
    """Resolve only existing text fields and citation lists in the reviewed JSON."""
    if not path.startswith("/"):
        raise ValueError("Expected a slash path.")
    node = draft
    for part in path[1:].split("/"):
        parent = node
        if isinstance(parent, list) and part.isascii() and part.isdecimal():
            key = int(part)
            if str(key) != part:
                raise ValueError("Use canonical zero-based indexes.")
        elif isinstance(parent, dict) and part.isidentifier():
            key = part
        else:
            raise ValueError("Not a single draft field.")
        node = parent[key]
    if not isinstance(node, str) and not (key == "facts" and isinstance(node, list)):
        raise ValueError("Finding covers more than one field.")
    return parent, key


def _repair_paths(draft, review_output):
    paths = []
    for findings in review_output.values():
        for finding in findings:
            if isinstance(finding, dict):
                path = finding.get("path")
            else:
                parts = [part.strip() for part in finding.split("|")]
                path = parts[0] if len(parts) == 5 and all(parts) else None
            if not path:
                continue
            if path.endswith("/id") or "/id/" in path:
                continue
            try:
                _repair_field(draft, path)
            except (ValueError, KeyError, IndexError):
                continue
            paths.append(path)
    unique = list(dict.fromkeys(paths))
    # Prefer the narrower leaf/list path; a parent object is never guessed into a child.
    return [path for path in unique
            if not any(other != path and other.startswith(path.rstrip("/") + "/")
                       for other in unique)]


def _preserves_sections(previous, revised):
    """Full-draft fallback may add missing content, not silently drop sections/items."""
    if isinstance(previous, dict):
        return isinstance(revised, dict) and all(
            key in revised and (key == "facts" or _preserves_sections(value, revised[key]))
            for key, value in previous.items()
        )
    if isinstance(previous, list):
        return isinstance(revised, list) and len(revised) >= len(previous) and all(
            _preserves_sections(old, new) for old, new in zip(previous, revised)
        )
    return True


def call_with_validation(
    client,
    system: str,
    user: str,
    validator: Callable[[dict], Tuple[List[str], List[str]]],
    max_retries: int = 2,
    temperature: Optional[float] = None,
    review_pack: bool = False,
    *,
    stage: str = "model_call",
    agent: Optional[str] = None,
    trial: Optional[str] = None,
    route: Optional[Tuple[str, str]] = None,
    audit: Optional[TrialAudit] = None,
    prompt_variant: Optional[str] = None,
    visible_context: Optional[dict] = None,
    parent_call_id: Optional[str] = None,
    emit_lifecycle: bool = True,
    output_normalizer: Optional[Callable[[dict], dict]] = None,
) -> dict:
    """Call the model, parse JSON, validate, and persist every attempt.

    Provider errors are retried and recorded with only a sanitized category. Raw
    provider error messages are never persisted because they may contain keys,
    headers, prompts or response bodies.
    """
    _validate_retry_count(max_retries)
    attempts: List[dict] = []
    obj = None
    prompt_user = user
    reviewed_base = None
    repair_paths = []
    repair_strategy = "initial_complete"
    targeted_failed = False
    feedback = []
    draft_text = ""
    last_warnings: List[str] = []
    system_visible = sanitize_visible_text(system)
    lifecycle = (audit is not None and emit_lifecycle
                 and stage in ("advocate", "judge"))

    if lifecycle:
        audit.emit_event("agent_started", stage=stage, agent=agent, attempt=1)

    for i in range(max_retries + 1):
        has_more = i < max_retries
        attempt_no = i + 1
        if i > 0 and audit is not None and emit_lifecycle:
            audit.emit_event("retry_started", stage=stage, agent=agent, attempt=attempt_no)
        started_at = utc_timestamp()
        started_mono = time.monotonic()
        call_id = audit.new_call_id() if audit is not None else None
        observer = audit.new_observer() if audit is not None else None
        current_user = sanitize_visible_text(prompt_user)
        audit_visible_context = dict(visible_context or {})
        if i > 0:
            audit_visible_context.update({
                "previous_draft": draft_text,
                "validation_errors": list(feedback),
                "repair_strategy": repair_strategy,
                "repair_paths": list(repair_paths),
            })

        provider_exc: Optional[BaseException] = None
        raw = None
        try:
            if audit is not None:
                used = audit.reserve_model_call()
                audit.emit_event("call_reserved", stage=stage, agent=agent, attempt=attempt_no,
                                 used=used)
            raw = invoke_client(
                client, route, system_visible, current_user,
                temperature=temperature, observer=observer,
            )
        except Exception as exc:  # provider/transport/budget failure
            provider_exc = exc

        ended_mono = time.monotonic()
        duration_ms = (ended_mono - started_mono) * 1000.0
        ended_at = utc_timestamp()

        if provider_exc is not None:
            category = _error_category(provider_exc)
            retryable = bool(getattr(provider_exc, "retryable", True))
            retry_scheduled = has_more and retryable
            attempt = _attempt_base(attempt_no, stage=stage, agent=agent, trial=trial,
                                    timestamp=started_at)
            attempt.update({
                "raw": None,
                "errors": [
                    f"provider error during {stage}: {category}; details redacted."
                ],
                "warnings": [],
                "error_category": category,
                "validation_outcome": "provider_error",
                "retry_status": "retry_scheduled" if retry_scheduled else "exhausted",
                "diagnostics": dict(getattr(provider_exc, "diagnostics", {}) or {}),
            })
            if call_id is not None:
                attempt["call_id"] = call_id
            attempts.append(attempt)
            if audit is not None and call_id is not None:
                audit.record_context(
                    call_id=call_id, agent=agent, stage=stage, attempt=attempt_no,
                    timestamp=started_at, system_message=system_visible,
                    user_message=current_user,
                    additional_visible_context=audit_visible_context,
                    prompt_variant=prompt_variant, parent_call_id=parent_call_id,
                    client=client, temperature=temperature, observer=observer,
                )
                _append_call_log(
                    audit, client=client, call_id=call_id, agent=agent, stage=stage,
                    attempt_no=attempt_no, started_at=started_at, ended_at=ended_at,
                    duration_ms=duration_ms, status="provider_error",
                    validation_outcome="provider_error", review_outcome=None,
                    retry_status=attempt["retry_status"], error_category=category,
                    output_text=None, observer=observer, parent_call_id=parent_call_id,
                    review_call_ids=[],
                )
            if retry_scheduled:
                continue
            break

        raw_original = raw if isinstance(raw, str) else str(raw)
        raw_text = sanitize_visible_text(raw_original)
        if audit is not None and call_id is not None:
            audit.record_context(
                call_id=call_id, agent=agent, stage=stage, attempt=attempt_no,
                timestamp=started_at, system_message=system_visible,
                user_message=current_user,
                    additional_visible_context=audit_visible_context,
                prompt_variant=prompt_variant, parent_call_id=parent_call_id,
                client=client, temperature=temperature, observer=observer,
            )
            if stage != "pack_review":
                audit.emit_event(
                    "generation_completed", stage=stage, agent=agent,
                    attempt=attempt_no, call_id=call_id,
                    duration_ms=round(duration_ms, 3),
                )

        try:
            # Parse the raw public response first; sanitize the structured values only.
            # Sanitizing raw JSON text before parsing could alter string content/quotes.
            parsed = extract_json(raw_original)
            obj = sanitize_value(parsed)
            if stage == "pack_review":
                obj = _normalize_review_output(obj)
            if repair_paths:
                if set(obj) != set(repair_paths):
                    # Some providers return the requested correction as a complete
                    # draft. Treat it only as a candidate for full validation and
                    # fresh review; never merge or approve it implicitly.
                    if not isinstance(obj, dict) or not reviewed_base or not (
                        {"position", "argument", "closing"} <= set(obj)
                        or {"verdict", "reasons", "limits_application"} <= set(obj)
                    ):
                        raise ValueError("Return exactly the requested replacement paths.")
                    candidate = deepcopy(reviewed_base)
                    for path in repair_paths:
                        source_parent, source_key = _repair_field(obj, path)
                        target_parent, target_key = _repair_field(candidate, path)
                        target_parent[target_key] = deepcopy(source_parent[source_key])
                    obj = candidate
                else:
                    reconstructed = deepcopy(reviewed_base)
                    for path in repair_paths:
                        parent, key = _repair_field(reconstructed, path)
                        parent[key] = obj[path]
                    obj = reconstructed
            errors, warnings = validator(obj)
            if reviewed_base is not None and not _preserves_sections(reviewed_base, obj):
                errors = [*errors, "Correction removed previously present fields or items."]
            errors = sanitize_value(list(errors)) if isinstance(errors, (list, tuple)) else [str(errors)]
            warnings = sanitize_value(list(warnings)) if isinstance(warnings, (list, tuple)) else []
        except Exception as exc:  # unparseable or malformed structure
            obj = None
            errors = [
                f"could not parse/validate output: {type(exc).__name__}: "
                f"{sanitize_error_text(str(exc), limit=240)}"
            ]
            warnings = []
        last_warnings = warnings

        attempt = _attempt_base(attempt_no, stage=stage, agent=agent, trial=trial,
                                timestamp=started_at)
        attempt.update({
            "raw": raw_text,
            "errors": errors,
            "warnings": warnings,
            "error_category": None,
            "validation_outcome": "validation_failed" if errors else "validated",
            "retry_status": "retry_scheduled" if errors and has_more else
                            ("exhausted" if errors else "accepted"),
        })
        if stage == "pack_review":
            simulated_review = _is_simulated_review_client(client)
            attempt["simulated_review"] = simulated_review
            attempt["semantic_approval"] = not simulated_review and not errors and not any(obj.values())
        if call_id is not None:
            attempt["call_id"] = call_id
        attempts.append(attempt)
        if repair_paths:
            attempt["repair_paths"] = list(repair_paths)
            attempt["reconstructed_draft"] = obj

        if audit is not None and stage != "pack_review":
            audit.emit_event(
                "validation_completed", stage=stage, agent=agent,
                attempt=attempt_no, call_id=call_id,
                validation_outcome=attempt["validation_outcome"],
                error_count=len(attempt["errors"]),
            )

        review_outcome: Optional[str] = "not_requested"
        review_call_ids: List[str] = []
        force_break = False

        if review_pack and not attempt["errors"]:
            if audit is not None:
                audit.emit_event(
                    "review_started", stage=stage, agent=agent,
                    attempt=attempt_no, call_id=call_id,
                )
            assignment = json.dumps(
                {"assignment": system_visible, "input": sanitize_visible_text(user), "draft": obj},
                ensure_ascii=False,
            )
            review = call_with_validation(
                client,
                prompts.PACK_REVIEW_SYSTEM,
                assignment,
                _validate_review,
                max_retries,
                temperature=0.0,
                review_pack=False,
                stage="pack_review",
                agent=agent,
                trial=trial,
                route=("grader", "pack"),
                audit=audit,
                prompt_variant="pack_review",
                visible_context={},
                parent_call_id=call_id,
                emit_lifecycle=False,
            )
            original_review_output = review.get("output") or {}
            review_contract_errors = _review_contract_errors(obj, original_review_output)
            original_review_record = deepcopy(review)
            if review_contract_errors and max_retries > 0:
                # Reviewer-contract recovery rechecks the identical draft; it
                # must not consume an advocate/judge generation retry.
                recovery_assignment = json.loads(assignment)
                recovery_assignment["assignment"] = (
                    recovery_assignment["assignment"]
                    + "\n\nReviewer contract correction guidance (apply only to this review):\n- "
                    + "\n- ".join(review_contract_errors)
                )
                review = call_with_validation(
                    client, prompts.PACK_REVIEW_SYSTEM,
                    json.dumps(recovery_assignment, ensure_ascii=False),
                    _validate_review, max_retries=0, temperature=0.0,
                    review_pack=False, stage="pack_review", agent=agent,
                    trial=trial, route=("grader", "pack"), audit=audit,
                    prompt_variant="pack_review", visible_context={},
                    parent_call_id=call_id, emit_lifecycle=False,
                )
                # A corrective re-review cannot erase actionable findings from
                # the original response merely because it corrected its schema
                # claim. Preserve those findings for the normal correction gate.
                corrected = review.get("output") if isinstance(review.get("output"), dict) else {}
                for category, findings in original_review_output.items():
                    if not isinstance(findings, list):
                        continue
                    preserved = [
                        finding for finding in findings
                        if not _review_contract_errors(obj, {category: [finding]})
                    ]
                    if preserved:
                        merged = []
                        for finding in [*preserved, *(corrected.get(category) or [])]:
                            if finding not in merged:
                                merged.append(finding)
                        corrected[category] = merged
                review["output"] = corrected
                review["original_review"] = original_review_record
            if audit is not None:
                audit.emit_event(
                    "review_completed", stage=stage, agent=agent,
                    attempt=attempt_no, call_id=call_id,
                    review_ok=bool(review.get("ok")),
                )
            simulated_review = _is_simulated_review_client(client)
            review["simulated"] = simulated_review
            review["semantic_approval"] = (
                not simulated_review and review["ok"] and not any(review["output"].values())
            )
            review["human_verification"] = "not_performed"
            review["review_type"] = (
                "simulated_synthetic" if simulated_review else "model_assignment_review"
            )
            attempt["pack_review"] = review
            review_call_ids = [
                a.get("call_id")
                for record in (review.get("original_review", {}), review)
                for a in record.get("attempts", [])
                if isinstance(a, dict) and a.get("call_id")
            ]
            if call_id is not None:
                # Includes the parent generation call id and review-chain call ids.
                attempt["review_call_ids"] = [call_id] + review_call_ids
            if not review["ok"]:
                errors = list(attempt["errors"])
                errors.append("Could not obtain a valid asset pack review.")
                attempt["errors"] = errors
                attempt["validation_outcome"] = "review_failed"
                attempt["retry_status"] = "exhausted"
                review_outcome = "failed"
                force_break = True
            else:
                errors = list(attempt["errors"])
                output = review.get("output") if isinstance(review.get("output"), dict) else {}
                contract_errors = _review_contract_errors(obj, output)
                for category, findings in output.items():
                    if isinstance(findings, list):
                        errors.extend(f"{category}: {finding}" for finding in findings)
                attempt["errors"] = sanitize_value(errors)
                if contract_errors:
                    errors.extend(contract_errors)
                    attempt["validation_outcome"] = "reviewer_contract_error"
                    attempt["errors"] = sanitize_value(errors)
                    semantic_findings = any(
                        not _review_contract_errors(obj, {key: [finding]})
                        for key, findings in output.items()
                        for finding in findings
                    )
                    attempt["retry_status"] = "retry_scheduled" if semantic_findings and has_more else "exhausted"
                    review_outcome = "failed"
                    if not semantic_findings:
                        force_break = True
                elif not errors:
                    attempt["validation_outcome"] = "validated"
                    attempt["retry_status"] = "accepted"
                    review_outcome = "passed"
                else:
                    review_outcome = "failed"
                    reviewed_base = obj
                    repair_paths = _repair_paths(obj, output)
                    repair_strategy = "targeted" if repair_paths else "complete"
                    if not has_more:
                        attempt["validation_outcome"] = "validation_failed"
                        attempt["retry_status"] = "exhausted"
                    else:
                        attempt["validation_outcome"] = "validation_failed"
                        attempt["retry_status"] = "retry_scheduled"
        elif stage == "pack_review":
            if attempt["errors"]:
                review_outcome = "validation_failed"
            else:
                findings_present = False
                if isinstance(obj, dict):
                    findings_present = any(
                        isinstance(value, list) and len(value) > 0
                        for value in obj.values()
                    )
                review_outcome = "failed" if findings_present else "passed"

        if audit is not None and call_id is not None:
            _append_call_log(
                audit, client=client, call_id=call_id, agent=agent, stage=stage,
                attempt_no=attempt_no, started_at=started_at, ended_at=ended_at,
                duration_ms=duration_ms, status="success",
                validation_outcome=attempt["validation_outcome"],
                review_outcome=review_outcome,
                retry_status=attempt["retry_status"],
                error_category=attempt.get("error_category"),
                output_text=raw_text, observer=observer,
                parent_call_id=parent_call_id, review_call_ids=review_call_ids,
            )

        errors = list(attempt["errors"])
        if not errors and attempt["validation_outcome"] == "validated":
            if output_normalizer is not None:
                obj = output_normalizer(obj)
            if lifecycle:
                audit.emit_event(
                    "agent_completed", stage=stage, agent=agent,
                    attempt=attempt_no, call_id=call_id, ok=True,
                )
            return {
                "ok": True,
                "output": obj,
                "warnings": last_warnings,
                "attempts": attempts,
            }

        if force_break or not has_more:
            break
        feedback = list(dict.fromkeys([*feedback, *errors]))
        draft_text = json.dumps(reviewed_base, ensure_ascii=False) if reviewed_base is not None else raw_text
        remaining_after_next = max_retries - (i + 1)
        use_targeted = bool(repair_paths) and not targeted_failed and remaining_after_next > 0
        if repair_paths and not use_targeted:
            repair_strategy = "complete_fallback"
        instruction = (
            "Resolve every identified problem within each affected field. Check the rest of "
            "that field for the same evidence errors. Return only a JSON object mapping "
            "exactly these paths to their corrected values: "
            + json.dumps(repair_paths)
            if use_targeted else
            "Return a complete corrected JSON object. Preserve unaffected fields, admissions, "
            "citations, objections and doubts; change only what the findings require."
        )
        prompt_user = build_retry_message(
            user, draft_text, feedback,
            "targeted" if use_targeted else "complete_fallback", repair_paths,
        )
        if repair_paths and use_targeted:
            targeted_failed = True

    if lifecycle:
        audit.emit_event(
            "agent_completed", stage=stage, agent=agent,
            attempt=len(attempts), call_id=attempts[-1].get("call_id") if attempts else None,
            ok=False,
        )
    return {"ok": False, "output": obj, "warnings": last_warnings, "attempts": attempts}


def _validate_review(review: dict) -> Tuple[List[str], List[str]]:
    if set(review) != {"evidence", "role", "required_output"}:
        return ["Review must cover evidence, role and required_output."], []
    for category, findings in review.items():
        if not isinstance(findings, list):
            return [f"{category} must be an array of non-empty findings."], []
        for finding in findings:
            if isinstance(finding, dict):
                required = {"category", "path", "claim", "evidence", "explanation", "correction"}
                if set(finding) != required or not all(isinstance(finding[k], str) and finding[k].strip()
                                                       for k in required):
                    return [f"{category} contains a malformed actionable finding."], []
            elif not isinstance(finding, str) or not finding.strip():
                return [f"{category} contains a malformed finding."], []
    return [], []


def _review_contract_errors(draft: dict, review: dict) -> List[str]:
    """Reject deterministic contradictions without suppressing semantic findings."""
    errors = []
    for findings in review.values():
        if not isinstance(findings, list):
            continue
        for finding in findings:
            if not isinstance(finding, dict):
                continue
            path = finding.get("path")
            explanation = str(finding.get("explanation", "")).lower()
            claim = str(finding.get("claim", "")).lower()
            evidence = str(finding.get("evidence", "")).lower()
            if path == "/strongest_against/facts":
                errors.append("reviewer_contract_error: strongest_against.facts is not an authoritative field")
            impossible_transport = (
                path == "/"
                and finding.get("category") in {"missing_field", "invalid_json"}
                and ("json" in claim or "parsing" in evidence)
                and ("extra data" in evidence or "trailing data" in explanation)
            ) or (
                "raw json" in explanation
                or "json parsing" in explanation
                or "characters after the closing brace" in explanation
                or "markdown fence" in explanation
            )
            if impossible_transport:
                errors.append("reviewer_contract_error: parsed validated draft cannot have transport trailing text")
            if path and isinstance(draft, dict):
                try:
                    _repair_field(draft, path)
                except (ValueError, KeyError, IndexError):
                    if "missing" in explanation or "required" in explanation:
                        errors.append(f"reviewer_contract_error: finding path is not present: {path}")
    return list(dict.fromkeys(errors))


def _normalize_review_output(review):
    """Normalize structured/legacy findings and drop only explicit successes."""
    if not isinstance(review, dict):
        return review
    normalized = {}
    for category, findings in review.items():
        if not isinstance(findings, list):
            normalized[category] = findings
            continue
        kept = []
        for finding in findings:
            if isinstance(finding, dict):
                correction = str(finding.get("correction", "")).strip().lower()
                explanation = str(finding.get("explanation", "")).strip().lower()
                if correction in {"none", "no change needed"} and _affirmative_observation(explanation):
                    continue
                kept.append(finding)
                continue
            text = str(finding).strip()
            lowered = text.lower().rstrip("|").strip()
            if lowered.endswith("acceptable; no change needed") and _affirmative_observation(lowered):
                continue
            parts = [part.strip() for part in text.rstrip("|").split("|", 4)]
            if len(parts) == 5 and all(parts):
                correction = parts[4].lower()
                explanation = parts[3].lower()
                if correction in {"none", "no change needed"} and _affirmative_observation(explanation):
                    continue
                kept.append({
                    "category": category, "path": parts[0], "claim": parts[1],
                    "evidence": parts[2], "explanation": parts[3],
                    "correction": parts[4],
                })
            else:
                kept.append(finding)
        normalized[category] = kept
    return normalized


def _affirmative_observation(text: str) -> bool:
    """Recognize only explicit compliance language, never substring fragments."""
    value = " ".join(str(text).lower().split()).strip(" .;:")
    if any(word in value.split() for word in ("unacceptable", "irrelevant", "noncompliant", "inadequate")):
        return False
    return value in {
        "acceptable", "compliant", "no violation", "passes",
        "acceptable; no change needed", "no change needed",
    } or value.startswith("citations relevant to ")


def run_advocate(client, key: str, max_retries: int = 2,
                 temperature: Optional[float] = None,
                 trial_id: Optional[str] = None,
                 audit: Optional[TrialAudit] = None,
                 review_pack: bool = True) -> dict:
    p = ADVOCATES[key]
    res = call_with_validation(
        client,
        prompts.advocate_system(key, p),
        prompts.advocate_user(),
        lambda o: validate_advocate(o, key, strict=True),
        max_retries,
        temperature,
        review_pack=review_pack,
        stage="advocate",
        agent=key,
        trial=trial_id,
        route=("advocate", key),
        audit=audit,
        prompt_variant="advocate",
    )
    res.update({
        "key": key,
        "name": p["name"],
        "side": p["side"],
        "model": requested_model(client, ("advocate", key)),
        "prompt_variant": "advocate",
    })
    return res


def run_judge(
    client, key: str, advocate_blocks: List[str], max_retries: int = 2,
    temperature: Optional[float] = None, variant: str = "full", review_pack: bool = False,
    trial_id: Optional[str] = None,
    audit: Optional[TrialAudit] = None,
) -> dict:
    p = JUDGES[key]
    res = call_with_validation(
        client,
        prompts.judge_system(key, p, variant),
        prompts.judge_user(advocate_blocks),
        lambda o: validate_judge(o, key, strict=(variant == "full")),
        max_retries,
        temperature,
        review_pack=review_pack,
        stage="judge",
        agent=key,
        trial=trial_id,
        route=("judge", key),
        audit=audit,
        prompt_variant=variant,
        output_normalizer=(lambda o: normalize_judge_questions(o, key))
        if variant == "full" else None,
    )
    res.update({
        "key": key,
        "name": f"{p['name']} - {p['title']}",
        "based_on": p["based_on"],
        "model": requested_model(client, ("judge", key)),
        "variant": variant,
        "prompt_variant": variant,
    })
    return res


def make_blocks(advocate_results: Dict[str, dict], order: List[str]) -> List[str]:
    return [
        prompts.render_advocate_output(k, ADVOCATES[k], advocate_results[k]["output"]) for k in order
    ]


def run_advocates(client, workers: int = 4, max_retries: int = 2,
                  temperature: Optional[float] = None,
                  out_dir: Optional[Path] = None,
                  trial_id: Optional[str] = None,
                  audit: Optional[TrialAudit] = None,
                  review_pack: bool = True) -> Dict[str, dict]:
    _validate_retry_count(max_retries)
    if out_dir is not None:
        trial_id = trial_id or Path(out_dir).name
    keys = list(ADVOCATES)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            k: ex.submit(run_advocate, client, k, max_retries, temperature,
                         trial_id, audit, review_pack)
            for k in keys
        }
        results = {k: f.result() for k, f in futs.items()}
    if out_dir is not None:
        for key, result in results.items():
            _dump(Path(out_dir) / "advocates" / f"{key}.json", result)
    bad = [k for k, r in results.items() if not r["ok"]]
    if bad:
        raise PipelineError(
            "Advocate output failed validation after retries for: " + ", ".join(bad)
            + ". Inspect the saved attempts for details."
        )
    return results


def run_judges(client, advocate_results: Dict[str, dict], order: List[str], workers: int = 3,
               max_retries: int = 2, temperature: Optional[float] = None,
               variant: str = "full", review_pack: bool = False,
               trial_id: Optional[str] = None,
               audit: Optional[TrialAudit] = None) -> Dict[str, dict]:
    """Each judge is a separate, stateless call. No judge ever sees another judge's ruling."""
    _validate_retry_count(max_retries)
    blocks = make_blocks(advocate_results, order)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            k: ex.submit(run_judge, client, k, blocks, max_retries, temperature,
                         variant, review_pack, trial_id, audit)
            for k in JUDGES
        }
        return {k: f.result() for k, f in futs.items()}


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sanitize_value(obj), indent=2, ensure_ascii=False), encoding="utf-8")


def _case_execution_mode(adv_client, judge_client) -> str:
    adv_mode = execution_mode(adv_client)
    judge_mode = execution_mode(judge_client)
    return adv_mode if adv_mode == judge_mode else f"{adv_mode}+{judge_mode}"


def _role_model_label(client, participants, assignment) -> str:
    """Human-readable model label for one role; unrouted clients report their model."""
    if assignment is None:
        return str(getattr(client, "model", "?"))
    if assignment.version == "single_llm":
        return assignment.models[next(iter(participants))]
    return ", ".join(assignment.models[p] for p in participants)


def run_case(
    adv_client,
    judge_client,
    out_dir: Path,
    seed: Optional[int] = None,
    shuffle: bool = False,
    max_retries: int = 2,
    adv_temperature: Optional[float] = None,
    judge_temperature: Optional[float] = None,
    on_event=None,
    pricing: Optional[dict] = None,
    limits: Optional[ExecutionLimits] = None,
    submission: Optional[dict] = None,
    review_policy: str = "enhanced_semantic_review",
) -> dict:
    _validate_retry_count(max_retries)
    limits = limits or ExecutionLimits.from_env()
    effective_retries = min(max_retries, limits.max_retries)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    start_mono = time.monotonic()
    audit = TrialAudit(
        out_dir, on_event=on_event, adv_client=adv_client, judge_client=judge_client,
        seed=seed, pricing=pricing, limits=limits, submission=submission,
        review_policy=review_policy,
    )
    trial_id = audit.trial_id
    audit.emit_event("trial_started", stage="trial", seed=seed, shuffle=bool(shuffle))

    order = list(ADVOCATES)
    if shuffle:
        random.Random(seed).shuffle(order)
    audit.advocate_order = list(order)

    try:
        standard = review_policy == "standard_academic"
        audit.emit_event("review_policy", policy=review_policy)
        adv = run_advocates(
            adv_client,
            max_retries=effective_retries,
            temperature=adv_temperature,
            out_dir=out_dir,
            trial_id=out_dir.name,
            audit=audit, review_pack=not standard,
        )

        audit.emit_event("judge_stage_started", stage="judge", order=order)
        judges = run_judges(
            judge_client,
            adv,
            order,
            max_retries=effective_retries,
            temperature=judge_temperature,
            review_pack=not standard,
            trial_id=out_dir.name,
            audit=audit,
        )
        for k, r in judges.items():
            _dump(out_dir / "judges" / f"{k}.json", r)
        rejected = [k for k, r in judges.items() if not r["ok"]]
        if rejected:
            raise PipelineError("Judge output failed validation for: " + ", ".join(rejected)
                                + ". Inspect the saved judge attempts.")

        advocate_prompts = {
            k: prompt_digest(prompts.advocate_system(k, p)) for k, p in ADVOCATES.items()
        }
        assignment = assignment_from_clients(adv_client, judge_client)
        reviewer_model = None
        identity_report = {}
        if assignment is not None:
            reviewer_model = (
                getattr(adv_client, "reviewer_model", None)
                or getattr(judge_client, "reviewer_model", None)
            )
            for client in (adv_client, judge_client):
                report_fn = getattr(client, "identity_report", None)
                if callable(report_fn):
                    identity_report = report_fn()
                    break
        generator_models = {
            "advocates": getattr(adv_client, "model", "?"),
            "judges": getattr(judge_client, "model", "?"),
        }
        if assignment is not None:
            generator_models = {
                "advocates": participant_models_for(assignment, ADVOCATES),
                "judges": participant_models_for(assignment, JUDGES),
            }
            if reviewer_model:
                generator_models["reviewer"] = reviewer_model
        model_routing = None
        if assignment is not None:
            model_routing = dict(assignment.to_record())
            model_routing.update({
                "reviewer_model": reviewer_model,
                "reviewer_model_is_participant_model": bool(
                    reviewer_model and reviewer_model in set(assignment.models.values())
                ),
                "identity_source": identity_report.get("identity_source"),
                "enforce_model_identity": identity_report.get("enforce_model_identity"),
                "identity_checked": identity_report.get("checked", 0),
                "identity_violations": identity_report.get("violations", []),
                "identity_aggregate_status": identity_report.get("aggregate_status"),
                "distinct_requested_participant_models": identity_report.get(
                    "distinct_requested_participant_models"
                ),
                "distinct_verified_participant_models": identity_report.get(
                    "distinct_verified_participant_models"
                ),
                "prompt_version": prompts.PROMPT_VERSION,
                "prompt_content": (
                    "identical to the single-LLM version; only participant model "
                    "assignment differs"
                ),
            })
            quota_report_fn = getattr(adv_client, "quota_report", None)
            if not callable(quota_report_fn):
                quota_report_fn = getattr(judge_client, "quota_report", None)
            if callable(quota_report_fn):
                model_routing["shared_quota"] = quota_report_fn()
        results = sanitize_value({
            "schema_version": SCHEMA_VERSION,
            "run_id": out_dir.name,
            "trial_id": trial_id,
            "case_id": "TRB-JS-001",
            "seed": seed,
            "reviewed": review_policy == "enhanced_semantic_review",
            "review_policy": review_policy,
            "semantic_review_status": (
                "not_performed" if review_policy == "standard_academic" else "performed"
            ),
            "execution_mode": _case_execution_mode(adv_client, judge_client),
            "prompt_version": prompts.PROMPT_VERSION,
            "prompt_hashes": {
                "advocates": advocate_prompts,
                "judges": judge_prompt_hashes(),
            },
            "generator_models": generator_models,
            "provider_config": {
                "advocates": client_snapshot(adv_client),
                "judges": client_snapshot(judge_client),
            },
            **({"model_routing": model_routing} if model_routing is not None else {}),
            "advocate_order_shown_to_judges": order,
            "advocate_model": _role_model_label(adv_client, ADVOCATES, assignment),
            "judge_model": _role_model_label(judge_client, JUDGES, assignment),
            "seconds": round(time.time() - t0, 1),
            "advocates": adv,
            "judges": judges,
            "note": "Verdicts are reported separately and are never merged.",
        })
        simulated_review = (
            _is_simulated_review_client(adv_client)
            or _is_simulated_review_client(judge_client)
        )
        standard_review = review_policy == "standard_academic"
        expected_participants = set(ADVOCATES) | set(JUDGES)
        participant_records = {**adv, **judges}

        def accepted_review(record):
            attempts = record.get("attempts", []) if isinstance(record, dict) else []
            for attempt in reversed(attempts):
                if (
                    isinstance(attempt, dict)
                    and attempt.get("validation_outcome") == "validated"
                    and isinstance(attempt.get("pack_review"), dict)
                    and not attempt.get("simulated_review", False)
                    and attempt["pack_review"].get("ok") is True
                    and attempt["pack_review"].get("semantic_approval") is True
                ):
                    return True
            return False

        semantic_approved = (
            not standard_review and not simulated_review
            and set(participant_records) == expected_participants
            and all(accepted_review(participant_records[name]) for name in expected_participants)
        )
        results["review_provenance"] = {
            "type": (
                "not_performed" if standard_review else
                "simulated_synthetic" if simulated_review else "model_assignment_review"
            ),
            "simulated": simulated_review,
            "semantic_approval": semantic_approved,
            "human_verification": "not_performed",
            "limitation": (
                "Structural validation was performed; independent semantic review was not performed."
                if standard_review else
                "Synthetic/mock assignment review is a simulation placeholder, not semantic "
                "approval or human verification."
                if simulated_review else
                "Assignment review was model-generated and is not independent human verification."
            ),
        }
        results["semantic_approval"] = semantic_approved
        results["human_verified"] = False
        results["human_verification"] = "not_performed"
        for client in (adv_client, judge_client):
            demo_meta = getattr(client, "demo_metadata", None)
            if isinstance(demo_meta, dict) and demo_meta:
                results["synthetic_demo"] = dict(demo_meta)
                break
        _dump(out_dir / "results.json", results)
        from .report import render_case_report
        (out_dir / "report.md").write_text(render_case_report(results), encoding="utf-8")
        duration_ms = (time.monotonic() - start_mono) * 1000.0
        audit.finalize("completed", results=results, total_duration_ms=duration_ms)
        audit.emit_event("trial_completed", stage="trial",
                         duration_ms=round(duration_ms, 3))
        return results
    except Exception as exc:
        duration_ms = (time.monotonic() - start_mono) * 1000.0
        category = _error_category(exc)
        if audit.call_budget.used >= limits.max_model_calls:
            recorded = audit.last_error_category()
            if recorded == "call_limit_exceeded":
                category = recorded
        if category == "pipeline_error":
            recorded = audit.last_error_category()
            if recorded:
                category = recorded
        try:
            audit.finalize("failed", results=None, total_duration_ms=duration_ms,
                           error_category=category)
        except Exception:
            # Preserve the original failure; partial audit files already written remain.
            pass
        audit.emit_event("trial_failed", stage="trial", error_category=category)
        raise
