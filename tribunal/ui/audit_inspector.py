"""Audit Inspector: session audit artifacts, provenance and download centre."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

import streamlit as st

from ..audit_analysis import ISO_LIMITATIONS, TRACE_LIMITATIONS
from ..facts import CASE_ID, FACTS
from . import components
from .components import empty_state, esc
from .courtroom import VERSION_LABELS
from .state import execute_trial, is_live_mode, mode_label, parse_session_json, session_call_log

DOWNLOAD_MIME = {
    "report.md": "text/markdown",
    "results.json": "application/json",
    "context.json": "application/json",
    "call_log.jsonl": "application/x-ndjson",
    "evidence_trace.json": "application/json",
    "isolation_report.json": "application/json",
    "metrics.json": "application/json",
    "manifest.json": "application/json",
}


def _pick(label: str, options: list, key: str, format_func=None):
    if not options:
        return None
    if key not in st.session_state or st.session_state.get(key) not in options:
        st.session_state[key] = options[0]
    if format_func is None:
        return st.selectbox(label, options, key=key)
    return st.selectbox(label, options, key=key, format_func=format_func)


def _display_json(data: Any, language: str = "json") -> None:
    st.code(json.dumps(data, indent=2, ensure_ascii=False), language=language)


def _run_demo() -> None:
    execute_trial("mock", confirmed=False)


def _overview(state) -> None:
    st.markdown("### Execution overview")
    manifest = parse_session_json("manifest.json")
    metrics = parse_session_json("metrics.json")
    if not isinstance(manifest, dict):
        empty_state(
            "No execution manifest",
            "Execute a mock demonstration or live trial to capture session audit artifacts.",
        )
        return
    mode = manifest.get("execution_mode") or state.get("result_mode") or "unknown"
    if mode == "mock" or str(mode).startswith("mock"):
        st.warning(
            "Offline mock demonstration — recorded execution_mode is mock (simulated). Mock "
            "assignment review is simulated, not semantic approval; human verification not performed."
        )
    elif is_live_mode(mode) or "openai" in str(mode) or "gemini" in str(mode) or "openrouter" in str(mode):
        st.info(f"Execution mode label: {mode_label(mode)}.")
    status = manifest.get("status", "unknown")
    if status != "completed":
        st.error(
            f"Run status: {status}. Error category: {manifest.get('error_category', 'unavailable')}. "
            "No completed report is presented as successful."
        )
    cols = st.columns(4)
    with cols[0]:
        components.meta_card("Trial ID", str(manifest.get("trial_id", "unavailable")))
    with cols[1]:
        components.meta_card("Run status", str(status))
    with cols[2]:
        components.meta_card("Execution mode", str(mode))
    with cols[3]:
        components.meta_card("Reviewed", "yes" if manifest.get("reviewed") else "no")
    review_prov = manifest.get("review_provenance") if isinstance(
        manifest.get("review_provenance"), dict
    ) else {}
    standard_review = manifest.get("review_policy") == "standard_academic"
    if review_prov.get("simulated") is True:
        st.warning(
            "Recorded review provenance: simulated synthetic assignment review — this is not "
            "semantic approval and human verification was not performed."
        )
    elif review_prov and not standard_review:
        st.caption(
            "Recorded review provenance: model-generated assignment review (not independent "
            "human verification); human verification: not performed."
        )
    st.caption(
        f"Run ID: {manifest.get('run_id', 'unavailable')} · Timestamp: "
        f"{manifest.get('timestamp', manifest.get('written_at', 'unavailable'))} · "
        f"Schema: v{manifest.get('schema_version', 'unavailable')} · "
        f"Seed: {manifest.get('seed', 'unavailable')} · "
        f"Review type: {'not_performed' if standard_review else review_prov.get('type', 'not recorded')} · "
        f"Semantic review: {'not performed' if standard_review else ('approved' if review_prov.get('semantic_approval') else 'not approved')} · "
        f"Human verification: {manifest.get('human_verification', 'not_performed')}"
    )
    git = manifest.get("git") if isinstance(manifest.get("git"), dict) else {}
    st.markdown(
        f"**Code provenance:** commit `{esc(git.get('commit') or 'unavailable')}` · "
        f"branch `{esc(git.get('branch') or 'unavailable')}` · working tree "
        f"`{esc(git.get('working_tree') or 'unavailable')}`. Uncommitted working-tree runs "
        "are recorded as dirty and are not a committed reproducible baseline."
    )
    limits = manifest.get("execution_limits") if isinstance(manifest.get("execution_limits"), dict) else {}
    st.markdown(
        "**Server-side execution limits:** max model calls "
        f"`{esc(limits.get('max_model_calls', 'unavailable'))}` · max retries "
        f"`{esc(limits.get('max_retries', 'unavailable'))}` · calls reserved "
        f"`{esc(manifest.get('model_calls_reserved', 'unavailable'))}`"
    )
    if isinstance(metrics, dict):
        counts = metrics.get("counts") if isinstance(metrics.get("counts"), dict) else {}
        st.markdown("**Recorded call counts**")
        st.dataframe(
            [{"metric": k, "value": v} for k, v in counts.items()],
            width="stretch", hide_index=True,
        )
        tokens = metrics.get("tokens") if isinstance(metrics.get("tokens"), dict) else {}
        st.caption(
            "Token usage: " + (
                "provider-reported metadata available" if tokens.get("available") is True
                else "unavailable — provider usage metadata was not reported; never estimated"
            ) + f" (calls with usage: {tokens.get('calls_with_usage', 'unavailable')}, "
                f"calls without usage: {tokens.get('calls_without_usage', 'unavailable')})."
        )
        st.caption(
            f"Total wall duration: {metrics.get('total_duration_ms', 'unavailable')} ms · "
            f"provider call duration: {metrics.get('provider_calls_duration_ms', 'unavailable')} ms · "
            f"application overhead: {metrics.get('application_overhead_ms', 'unavailable')} ms."
        )
    model_config = manifest.get("model_config")
    if isinstance(model_config, dict):
        st.markdown("**Sanitized model configuration**")
        _display_json(model_config)
        st.caption("Provider snapshots never include API keys, authorization headers or response bodies.")

    # Version, assignment and identity verification (Turn 07B / 07C).
    execution_routing = manifest.get("execution_routing") if isinstance(
        manifest.get("execution_routing"), dict
    ) else {}
    if execution_routing:
        st.markdown("**Execution version and model assignment**")
        cols = st.columns(4)
        with cols[0]:
            components.meta_card(
                "Version",
                VERSION_LABELS.get(
                    execution_routing.get("execution_version"),
                    execution_routing.get("execution_version", "legacy"),
                ),
            )
        with cols[1]:
            components.meta_card(
                "Reviewer model",
                esc(execution_routing.get("reviewer_model") or "not recorded"),
            )
        with cols[2]:
            components.meta_card(
                "Distinct participant models",
                str(execution_routing.get("distinct_participant_models", "unavailable")),
            )
        with cols[3]:
            components.meta_card(
                "Identity status",
                esc(execution_routing.get("identity_aggregate_status", "not recorded")),
            )
        participant_models = execution_routing.get("participant_models") or {}
        if participant_models:
            st.caption("Participant-to-model assignment:")
            rows = [
                {
                    "participant": esc(p),
                    "model": esc(m),
                }
                for p, m in participant_models.items()
            ]
            st.dataframe(rows, width="stretch", hide_index=True)
        identity_checked = execution_routing.get("identity_checked", 0)
        identity_violations = execution_routing.get("identity_violations") or []
        requested = execution_routing.get("distinct_requested_participant_models")
        verified = execution_routing.get("distinct_verified_participant_models")
        st.caption(
            f"Identity checks: {identity_checked} call(s), {len(identity_violations)} unexpected · "
            f"distinct requested participant models: {requested if requested is not None else 'unavailable'} · "
            f"distinct verified participant models: {verified if verified is not None else 'unavailable'}"
        )
        shared_quota = execution_routing.get("shared_quota") or {}
        if isinstance(shared_quota, dict) and shared_quota.get("scope"):
            st.caption(
                f"Shared quota: {shared_quota.get('outbound_requests', 0)} request(s) of "
                f"{shared_quota.get('max_model_calls', 0)} budget · "
                f"{shared_quota.get('requests_last_minute', 0)}/minute window · "
                f"scope: {esc(shared_quota.get('scope', ''))}"
            )


def _context_inspector(state) -> None:
    context = parse_session_json("context.json")
    calls = context.get("calls") if isinstance(context, dict) and isinstance(context.get("calls"), list) else []
    calls = [c for c in calls if isinstance(c, dict)]
    if not calls:
        st.caption("No captured invocation-boundary context is available for this session.")
        return
    by_id = {str(c.get("call_id")): c for c in calls}
    call_id = _pick("Select recorded call", list(by_id), "audit_context_call")
    call = by_id.get(call_id, {})
    cols = st.columns(3)
    with cols[0]:
        components.meta_card("Agent / stage", f"{call.get('agent', '—')} · {call.get('stage', '—')}")
    with cols[1]:
        components.meta_card("Attempt / mode", f"{call.get('attempt', '—')} · {call.get('execution_mode', '—')}")
    with cols[2]:
        components.meta_card("Model / variant", f"{call.get('model', '—')} · {call.get('prompt_variant', '—')}")
    st.caption(
        f"Call ID: {call.get('call_id', '—')} · Timestamp: {call.get('timestamp', '—')} · "
        f"Parent call ID: {call.get('parent_call_id') or 'none'} · Prompt version: "
        f"{call.get('prompt_version', '—')}"
    )
    st.caption(
        f"System SHA-256: {call.get('system_sha256', '—')} · User SHA-256: "
        f"{call.get('user_sha256', '—')} · Prompt hash: {call.get('prompt_hash', '—')}"
    )
    verification = call.get("provider_request_verification")
    if verification:
        st.caption(
            "Provider request hash verification: "
            + (json.dumps(verification, ensure_ascii=False) if isinstance(verification, dict) else str(verification))
        )
    settings = call.get("generation_settings")
    if isinstance(settings, dict):
        st.caption("Effective generation settings: " + json.dumps(settings, ensure_ascii=False))
    with st.expander("Sanitized system prompt (captured model-visible text)", expanded=False):
        st.code(str(call.get("system_message", "")), language="text")
    with st.expander("Sanitized user prompt (captured model-visible text)", expanded=True):
        st.code(str(call.get("user_message", "")), language="text")
    extra = call.get("additional_visible_context")
    if extra:
        with st.expander("Additional visible context", expanded=False):
            _display_json(extra)
    st.caption(
        "Context capture stores only sanitized model-visible inputs and hashes. Hidden reasoning, "
        "credentials, headers and raw provider bodies are never stored. Deterministic redaction "
        "is pattern-based and cannot detect arbitrary private text."
    )


def _call_log(state) -> None:
    records = session_call_log()
    if not records:
        st.caption("No sanitized model call log records are available for this session.")
        return
    total = len(records)
    search = st.text_input("Search call log", key="audit_log_search",
                           placeholder="agent, stage, call id, status, error category…")
    stages = sorted({str(r.get("stage")) for r in records if r.get("stage") is not None})
    stage = _pick("Filter by stage", ["All stages"] + stages, "audit_log_stage")
    statuses = sorted({str(r.get("status")) for r in records if r.get("status") is not None})
    status_filter = _pick("Filter by status", ["All statuses"] + statuses, "audit_log_status")
    filtered = []
    needle = (search or "").strip().lower()
    for record in records:
        if stage != "All stages" and str(record.get("stage")) != stage:
            continue
        if status_filter != "All statuses" and str(record.get("status")) != status_filter:
            continue
        haystack = " ".join(
            str(record.get(k) or "") for k in
            ("call_id", "agent", "stage", "attempt_kind", "status", "validation_outcome",
             "review_outcome", "retry_status", "error_category", "model", "provider",
             "execution_mode")
        ).lower()
        if needle and needle not in haystack:
            continue
        filtered.append(record)
    st.caption(f"Showing {len(filtered)} of {total} actual recorded calls.")
    rows = []
    for record in filtered:
        rows.append({
            "call_id": record.get("call_id"),
            "agent": record.get("agent"),
            "stage": record.get("stage"),
            "attempt": record.get("attempt"),
            "kind": record.get("attempt_kind"),
            "status": record.get("status"),
            "validation": record.get("validation_outcome"),
            "review": record.get("review_outcome"),
            "retry": record.get("retry_status"),
            "duration_ms": record.get("duration_ms"),
            "error_category": record.get("error_category"),
            "model": record.get("model"),
            "mode": record.get("execution_mode"),
        })
    st.dataframe(rows, width="stretch", hide_index=True)
    if filtered:
        ids = [str(r.get("call_id")) for r in filtered]
        selected = _pick("Inspect call record", ids, "audit_log_call")
        record = next((r for r in filtered if str(r.get("call_id")) == selected), None)
        if record:
            with st.expander("Selected call details (sanitized)", expanded=False):
                _display_json(record)


def _isolation(state) -> None:
    report = parse_session_json("isolation_report.json")
    if not isinstance(report, dict):
        st.caption("No isolation report is available for this session.")
        return
    overall = report.get("overall_status", "UNKNOWN")
    if overall == "PASS":
        st.success(
            "Recorded deterministic isolation checks: PASS. These checks cover captured "
            "model-visible context and provenance only."
        )
    else:
        st.error(
            f"Recorded deterministic isolation checks: {overall}. Failed or unverified checks "
            "are shown explicitly."
        )
    checks = report.get("checks") if isinstance(report.get("checks"), list) else []
    rows = []
    for check in checks:
        if not isinstance(check, dict):
            continue
        rows.append({
            "id": check.get("id"),
            "status": check.get("status"),
            "description": check.get("description"),
            "call_ids": len(check.get("call_ids") or []),
            "failure_explanation": check.get("failure_explanation") or "",
        })
    st.dataframe(rows, width="stretch", hide_index=True)
    for check in checks:
        if not isinstance(check, dict):
            continue
        with st.expander(f"{check.get('id', 'check')} · {check.get('status', 'UNKNOWN')} — {check.get('description', '')}", expanded=False):
            _display_json({
                "evidence": check.get("evidence"),
                "call_ids": check.get("call_ids"),
                "failure_explanation": check.get("failure_explanation") or "",
            })
    st.caption(ISO_LIMITATIONS)


def _evidence_explorer(state) -> None:
    trace = parse_session_json("evidence_trace.json")
    if not isinstance(trace, dict):
        st.caption("No evidence trace is available for this session.")
        return
    facts = trace.get("facts") if isinstance(trace.get("facts"), dict) else {}
    if not facts:
        st.caption("Evidence trace contains no fact records.")
        return
    fact_ids = [fid for fid in FACTS if fid in facts] + [fid for fid in facts if fid not in FACTS]
    fact_id = _pick("Inspect agreed fact F1–F8", fact_ids, "audit_fact_select")
    entry = facts.get(fact_id) if isinstance(facts.get(fact_id), dict) else {}
    st.markdown(f"### {esc(fact_id)}")
    st.markdown(esc(entry.get("original_fact", FACTS.get(fact_id, ""))))
    st.caption(f"Source: {entry.get('source', 'unavailable')}")
    citing = entry.get("citing_agents") if isinstance(entry.get("citing_agents"), list) else []
    st.markdown(
        "**Citing agents:** " + (", ".join(esc(a) for a in citing) if citing else "none recorded")
        + f" · **Citation frequency:** {entry.get('citation_frequency', len(citing))}"
    )
    st.caption(
        "Citation validity: " + (
            "valid ID in agreed record F1–F8" if fact_id in FACTS else "invalid / unknown fact ID"
        ) + ". Semantic support: unverified — a recorded citation does not prove the fact "
        "semantically supports the claim."
    )
    points = entry.get("referencing_argument_points")
    if isinstance(points, list) and points:
        st.markdown("**Referencing argument points**")
        for point in points:
            if not isinstance(point, dict):
                continue
            st.markdown(
                f"- {esc(point.get('agent'))} point {esc(point.get('point_index'))}: "
                f"{esc(point.get('point'))} "
                f"<span class='tribunal-small'>call {esc(point.get('call_id', '—'))}</span>",
                unsafe_allow_html=True,
            )
    else:
        st.caption("No argument points reference this fact in the recorded trace.")
    reasons = entry.get("referencing_judicial_reasons")
    if isinstance(reasons, list) and reasons:
        st.markdown("**Referencing judicial reasons**")
        for reason in reasons:
            if not isinstance(reason, dict):
                continue
            st.markdown(
                f"- {esc(reason.get('agent'))} reason {esc(reason.get('reason_index'))}: "
                f"{esc(reason.get('reason'))} "
                f"<span class='tribunal-small'>call {esc(reason.get('call_id', '—'))}</span>",
                unsafe_allow_html=True,
            )
    else:
        st.caption("No judicial reasons reference this fact in the recorded trace.")

    for label, trace_key in (
        ("Argument claim flags", "argument_to_evidence"),
        ("Judicial reason flags", "judicial_reason_to_evidence"),
    ):
        entries = trace.get(trace_key)
        if not isinstance(entries, list):
            continue
        matching = [
            e for e in entries
            if isinstance(e, dict) and fact_id in (e.get("evidence_fact_ids") or [])
        ]
        with st.expander(f"{label} ({len(matching)} matching claim(s))", expanded=False):
            if not matching:
                st.caption("No matching claim entries for this fact.")
            for claim in matching:
                st.markdown(
                    f"**{esc(claim.get('agent'))}** — {esc(claim.get('point', claim.get('reason', '')))}"
                )
                st.caption(
                    f"Citation validity: {claim.get('citation_validity', 'unknown')} · "
                    f"Semantic support: {claim.get('semantic_support', 'unverified')} · "
                    "Deterministic flags: "
                    + ("; ".join(str(f) for f in (claim.get("deterministic_flags") or [])) or "none")
                )
    st.caption(TRACE_LIMITATIONS)


def _role_attempts_table(attempts: list) -> list[dict]:
    rows = []
    for attempt in attempts:
        if not isinstance(attempt, dict):
            continue
        rows.append({
            "attempt": attempt.get("attempt"),
            "stage": attempt.get("stage"),
            "validation_outcome": attempt.get("validation_outcome"),
            "review": (
                "passed" if isinstance(attempt.get("pack_review"), dict) and attempt["pack_review"].get("ok")
                else "failed" if isinstance(attempt.get("pack_review"), dict)
                else "—"
            ),
            "retry_status": attempt.get("retry_status"),
            "error_category": attempt.get("error_category"),
            "errors": len(attempt.get("errors") or []),
            "warnings": len(attempt.get("warnings") or []),
            "call_id": attempt.get("call_id"),
        })
    return rows


def _validation_retries(state) -> None:
    metrics = parse_session_json("metrics.json")
    limits = metrics.get("execution_limits") if isinstance(metrics, dict) and isinstance(metrics.get("execution_limits"), dict) else {}
    if limits:
        st.caption(
            "Bounded execution limits: max model calls "
            f"{limits.get('max_model_calls', 'unavailable')}; max retries "
            f"{limits.get('max_retries', 'unavailable')}; hard retry bound "
            f"{limits.get('max_bounded_retries', 'unavailable')}."
        )
    artifacts = state.get("audit_artifacts", {})
    records_by_group: dict[str, dict] = {"advocates": {}, "judges": {}}
    for rel, raw in sorted(artifacts.items()):
        for group in records_by_group:
            if rel.startswith(group + "/") and rel.endswith(".json"):
                try:
                    parsed = json.loads(raw.decode("utf-8", "ignore"))
                except (ValueError, UnicodeDecodeError):
                    continue
                if isinstance(parsed, dict):
                    records_by_group[group][rel.split("/", 1)[1][:-5]] = parsed
    if not any(records_by_group.values()):
        st.caption("No role validation records are available for this session.")
        return
    for group, records in records_by_group.items():
        if not records:
            continue
        st.markdown(f"**{group.capitalize()} validation and retries**")
        for key in sorted(records):
            record = records[key]
            attempts = record.get("attempts") if isinstance(record.get("attempts"), list) else []
            name = record.get("name") or key
            ok = record.get("ok") is True
            with st.expander(
                f"{name} · {'accepted' if ok else 'failed / withheld'} · {len(attempts)} attempt(s)",
                expanded=False,
            ):
                rows = _role_attempts_table(attempts)
                if rows:
                    st.dataframe(rows, width="stretch", hide_index=True)
                for attempt in attempts:
                    if not isinstance(attempt, dict):
                        continue
                    errors = attempt.get("errors") if isinstance(attempt.get("errors"), list) else []
                    warnings = attempt.get("warnings") if isinstance(attempt.get("warnings"), list) else []
                    if errors:
                        st.caption(f"Attempt {attempt.get('attempt')} errors: " + "; ".join(str(e) for e in errors))
                    if warnings:
                        st.caption(f"Attempt {attempt.get('attempt')} warnings (leads only): " + "; ".join(str(w) for w in warnings))
                    review = attempt.get("pack_review")
                    if isinstance(review, dict):
                        review_attempts = review.get("attempts") if isinstance(review.get("attempts"), list) else []
                        st.caption(
                            f"Attempt {attempt.get('attempt')} assignment review: "
                            f"{'passed' if review.get('ok') else 'failed'} · "
                            f"{len(review_attempts)} review call(s) · "
                            f"type: {review.get('review_type', 'not recorded')} · "
                            f"character: {review.get('type', 'not recorded')} · "
                            f"simulated: {'yes' if review.get('simulated') else 'no'} · "
                            f"semantic approval: {'yes' if review.get('semantic_approval') else 'no'} · "
                            "human verification: not performed"
                        )
                        if review_attempts:
                            st.dataframe(_role_attempts_table(review_attempts),
                                         width="stretch", hide_index=True)
    st.caption(
        "Validation errors and deterministic warnings are structural/heuristic signals, not proof "
        "of semantic truth. A simulated/mock assignment review is never semantic approval; "
        "human verification is not performed. Sanitized provider categories never include raw "
        "provider bodies."
    )


def _manifest(state) -> None:
    manifest = parse_session_json("manifest.json")
    if not isinstance(manifest, dict):
        st.caption("No manifest is available for this session.")
        return
    artifacts = state.get("audit_artifacts", {})
    checksums = manifest.get("artifact_checksums") if isinstance(manifest.get("artifact_checksums"), dict) else {}
    checked, missing, modified = 0, [], []
    for rel, expected in sorted(checksums.items()):
        raw = artifacts.get(rel)
        if raw is None:
            missing.append(rel)
            continue
        actual = hashlib.sha256(raw).hexdigest()
        checked += 1
        if not isinstance(expected, str) or actual != expected:
            modified.append(rel)
    ok = not missing and not modified and bool(checked)
    if ok:
        st.success(
            f"Manifest checksum check passed for {checked} captured artifact(s) in this session."
        )
    else:
        st.warning(
            f"Manifest checksum check: verified {checked}; missing {len(missing)}; modified "
            f"{len(modified)}. Inspect integrity findings below."
        )
    rows = []
    for rel in sorted(checksums):
        rows.append({
            "artifact": rel,
            "recorded_sha256": checksums[rel],
            "in_session_status": "modified" if rel in modified else ("missing" if rel in missing else "matched"),
        })
    if rows:
        st.dataframe(rows, width="stretch", hide_index=True)
    st.caption(
        "Checksums establish in-session artifact integrity and exclude manifest.json itself; "
        "they do not prove semantic truth or deterministic live generation."
    )
    with st.expander("Manifest contents", expanded=False):
        _display_json(manifest)


def _downloads(state) -> None:
    artifacts = state.get("audit_artifacts", {})
    bundle = state.get("audit_bundle")
    if not artifacts and not bundle:
        empty_state(
            "No audit downloads yet",
            "Execute a trial to populate downloadable artifacts. Only artifacts genuinely "
            "produced by the run are offered; failed runs never offer a completed report.",
        )
        return
    mode_slug = state.get("result_mode") or "run"
    st.caption(
        "Only genuinely existing sanitized artifacts are listed. Failed runs omit results.json "
        "and report.md."
    )
    if bundle:
        st.download_button(
            "Download audit bundle (ZIP)",
            data=bundle,
            file_name=f"{CASE_ID}-{mode_slug}-audit.zip",
            mime="application/zip",
            key="audit_download_zip",
        )
    ordered = [
        "report.md", "results.json", "context.json", "call_log.jsonl",
        "evidence_trace.json", "isolation_report.json", "metrics.json", "manifest.json",
    ]
    cols = st.columns(2)
    for index, rel in enumerate(ordered):
        raw = artifacts.get(rel)
        if raw is None:
            continue
        filename = f"{CASE_ID}-{rel}"
        with cols[index % 2]:
            st.download_button(
                f"Download {rel}",
                data=raw,
                file_name=filename,
                mime=DOWNLOAD_MIME.get(rel, "application/octet-stream"),
                key="audit_download_" + rel.replace(".", "_"),
            )
    extra = sorted(rel for rel in artifacts if rel not in ordered and not rel.startswith("advocates/")
                   and not rel.startswith("judges/"))
    if extra:
        st.caption("Other captured artifacts: " + ", ".join(extra))


def render_audit_inspector() -> None:
    state = st.session_state
    components.eyebrow("Transparency")
    st.header("Audit Inspector")
    st.caption(
        "Inspect the current session's execution provenance, sanitized invocation context, call "
        "log, isolation checks, evidence trace, validation attempts, manifest and downloads. "
        "Historical runs are never modified from the browser."
    )
    artifacts = state.get("audit_artifacts", {})
    if not artifacts:
        st.info(
            "No trial audit artifacts are in this session yet. Opening this page makes no "
            "model calls. Execute the offline synthetic demonstration or an explicitly "
            "confirmed live trial to inspect audit records."
        )
        st.button(
            "Run offline synthetic demonstration",
            key="audit_run_demo",
            type="primary",
            on_click=_run_demo,
        )
    tabs = st.tabs([
        "Execution overview",
        "Context inspector",
        "Call log",
        "Isolation checks",
        "Evidence explorer",
        "Validation & retries",
        "Manifest",
        "Download centre",
    ])
    with tabs[0]:
        _overview(state)
    with tabs[1]:
        _context_inspector(state)
    with tabs[2]:
        _call_log(state)
    with tabs[3]:
        _isolation(state)
    with tabs[4]:
        _evidence_explorer(state)
    with tabs[5]:
        _validation_retries(state)
    with tabs[6]:
        _manifest(state)
    with tabs[7]:
        _downloads(state)
