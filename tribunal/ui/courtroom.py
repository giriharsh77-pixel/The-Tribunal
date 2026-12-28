"""Live Courtroom: explicit execution controls and real lifecycle progress."""
from __future__ import annotations

from typing import Optional

import streamlit as st

from .. import recorded, public_free, llm, routing
from ..facts import CASE_ID, FACT_TITLES, FACTS
from ..profiles import ADVOCATES, JUDGES
from ..safeguards import (MAX_BOUNDED_RETRIES, MIN_ENHANCED_MODEL_CALLS,
                          MIN_STANDARD_MODEL_CALLS, assert_live_execution_allowed)
from . import components
from .components import empty_state, esc
from .state import (
    PROVIDER_LIVE,
    PROVIDER_FREE,
    PROVIDER_MOCK,
    current_limits,
    is_live_mode,
    live_config_disclosure,
    mode_label,
    parse_session_json,
    request_navigation,
    select_execution_version,
    session_call_log,
)
from tribunal.ui import state as tribunal_ui_state

# Participant display metadata: key -> (name, role, side/lens)
PARTICIPANT_ROLES = {
    "jon": ("Jon Snow", "Advocate", "Defense"),
    "tyrion": ("Tyrion Lannister", "Advocate", "Defense"),
    "daenerys": ("Daenerys Targaryen", "Advocate", "Prosecution"),
    "grey_worm": ("Grey Worm", "Advocate", "Prosecution"),
    "kant": ("Judge A — Kant", "Judge", "Duty and Right"),
    "mill": ("Judge B — Mill", "Judge", "Harm and Liberty"),
    "arendt": ("Judge C — Arendt", "Judge", "Power and Responsibility"),
}

VERSION_LABELS = {
    "single_llm": "Version 1 — Single LLM",
    "multi_llm": "Version 2 — Seven distinct LLMs",
}

VERSION_SUBTITLES = {
    "single_llm": "One language model performs all four advocate and three judicial roles using independent contexts.",
    "multi_llm": "Seven different language models perform the seven participant roles under the same case conditions.",
}

VERSION_STATS = {
    "single_llm": (1, 4, 3),
    "multi_llm": (7, 4, 3),
}


def _sync_confirmation() -> None:
    st.session_state.live_confirmed = bool(st.session_state.get("confirm_live"))


def _go(page: str) -> None:
    request_navigation(page)


def _version_key(label: str) -> Optional[str]:
    for key, value in VERSION_LABELS.items():
        if value == label:
            return key
    return None


def _version_assignment(secrets: dict, version: Optional[str]) -> dict:
    """Resolve the participant model assignment for a version without making a call.

    Returns a dict with keys: version_key, models, reviewer_model, configured,
    status, reason. For the public free lane this reads server-side Settings;
    for the offline mock lane it returns simulated assignments.
    """
    result: dict = {
        "version_key": version,
        "models": {},
        "reviewer_model": None,
        "configured": False,
        "status": "Configuration required",
        "reason": "No execution version selected.",
    }
    if version is None:
        return result
    result["version_key"] = version
    if version == "single_llm":
        result["advocates"] = 4
        result["judges"] = 3
    else:
        result["advocates"] = 4
        result["judges"] = 3

    mode = st.session_state.get("provider_choice", PROVIDER_MOCK)
    if mode == PROVIDER_FREE:
        try:
            cfg = public_free.Settings.load(secrets, env={}, version=version)
            models = dict(cfg.models) if cfg.models else {}
            result["models"] = models
            result["reviewer_model"] = cfg.reviewer_model
            result["configured"] = bool(models) and bool(cfg.reviewer_model)
            status, reason = public_free.readiness(
                secrets, confirmed=True, cooldown_until=0, env={}, version=version,
            )
            result["status"] = status
            result["reason"] = reason
        except public_free.PublicError as exc:
            result["status"] = exc.readiness
            result["reason"] = str(exc)
    else:
        # Mock or private live: assignment is conceptual; report configured.
        if version == "single_llm":
            result["models"] = {p: f"mock:demo-{version}-model" for p in routing.PARTICIPANTS}
            result["reviewer_model"] = "mock:demo-reviewer"
            result["configured"] = True
            result["status"] = "Ready"
            result["reason"] = "Offline mock demonstration; no provider calls."
        else:
            result["models"] = {
                p: f"mock:demo-{p}-model" for p in routing.PARTICIPANTS
            }
            result["reviewer_model"] = "mock:demo-reviewer"
            result["configured"] = True
            result["status"] = "Ready"
            result["reason"] = "Offline mock demonstration; no provider calls."
    return result


def _render_readiness_panel(status: str, reason: str) -> None:
    tone = "success" if status == "Ready" else ("warning" if status == "Confirmation required" else "neutral")
    st.markdown("**Version readiness**")
    components.badge(status, tone)
    st.caption(reason or "No status recorded.")


def _render_assignment_dashboard(assignment: dict) -> None:
    """Show the participant model assignment table before execution."""
    st.subheader("Model assignment dashboard")
    st.caption(
        "Participant-to-model assignments are configured server-side and never "
        "exposed for browser editing. The reviewer is tracked separately and is "
        "not an eighth participant."
    )
    version_key = assignment.get("version_key")
    cols = st.columns(4)
    headers = ["Participant", "Role", "Assigned model", "Configuration status"]
    for col, header in zip(cols, headers):
        col.markdown(f"**{esc(header)}**")
    models = assignment.get("models", {}) or {}
    reviewer_model = assignment.get("reviewer_model")
    configured = assignment.get("configured", False)
    status = assignment.get("status", "Configuration required")
    for participant in routing.PARTICIPANTS:
        name, role, lens = PARTICIPANT_ROLES[participant]
        model = models.get(participant)
        model_display = esc(model) if model else "Not configured"
        status_display = "Configured" if (model and configured) else "Pending"
        row_cols = st.columns(4)
        row_cols[0].markdown(esc(name))
        row_cols[1].markdown(f"{role} · {lens}")
        row_cols[2].markdown(model_display)
        row_cols[3].markdown(status_display)
    st.markdown("**Auxiliary reviewer (separate, not a participant model)**")
    st.markdown(
        f"- Reviewer model: {esc(reviewer_model) if reviewer_model else 'Not configured'}"
    )
    if version_key == "single_llm":
        st.caption("Version 1: one participant model shared by all seven roles.")
    else:
        st.caption("Version 2: seven distinct participant models, one per role.")
    st.caption(f"Readiness: {status} — {assignment.get('reason', '')}")


def _agent_status(key: str, events: list[dict], final_status: str) -> str:
    status = "Waiting"
    for event in events:
        if not isinstance(event, dict) or event.get("agent") != key:
            continue
        name = event.get("event")
        if name == "agent_started":
            status = "Generating"
        elif name == "retry_started":
            status = "Revising"
        elif name == "generation_completed":
            status = "Validating"
        elif name == "validation_completed":
            if event.get("error_count"):
                status = "Revising"
            else:
                status = "Under review"
        elif name == "review_started":
            status = "Under review"
        elif name == "review_completed":
            if status not in ("Completed", "Failed"):
                status = "Under review"
        elif name == "agent_completed":
            status = "Completed" if event.get("ok") else "Failed"
    if final_status == "completed" and status == "Waiting":
        # Defensive fallback for compatible artifacts without recorded events.
        return "Completed"
    return status


def _status_tone(status: str) -> str:
    return {
        "Completed": "success",
        "Failed": "danger",
        "Generating": "gold",
        "Validating": "gold",
        "Under review": "defense",
        "Revising": "warning",
        "Waiting": "neutral",
    }.get(status, "neutral")


def _agent_details(key: str, stage: str, events: list[dict], call_log: list[dict],
                   metrics: Optional[dict], records: dict) -> dict:
    agent_calls = [c for c in call_log if c.get("agent") == key]
    generation_calls = [c for c in agent_calls if c.get("stage") == stage]
    review_calls = [c for c in agent_calls if c.get("stage") == "pack_review"]
    record = records.get(key) if isinstance(records, dict) else None
    attempts = None
    if isinstance(record, dict) and isinstance(record.get("attempts"), list):
        attempts = len(record["attempts"])
    elif generation_calls:
        attempts = len(generation_calls)
    latest = generation_calls[-1] if generation_calls else {}
    review_status = "not recorded"
    if isinstance(record, dict):
        rec_attempts = record.get("attempts") if isinstance(record.get("attempts"), list) else []
        if rec_attempts and isinstance(rec_attempts[-1], dict):
            review = rec_attempts[-1].get("pack_review")
            if isinstance(review, dict):
                review_status = "passed" if review.get("ok") and not any(
                    (review.get("output") or {}).values()) else "failed"
            elif review_calls:
                review_status = "passed" if all(c.get("review_outcome") == "passed" for c in review_calls) else "failed"
    elif review_calls:
        review_status = "passed" if all(c.get("review_outcome") == "passed" for c in review_calls) else "failed"
    review_events = [
        e for e in events
        if isinstance(e, dict) and e.get("agent") == key and e.get("event") == "review_completed"
    ]
    if review_events and review_status == "not recorded":
        review_status = "passed" if review_events[-1].get("review_ok") else "failed"
    duration = None
    if isinstance(metrics, dict):
        per = metrics.get("per_agent") if isinstance(metrics.get("per_agent"), dict) else {}
        slot = per.get(key) if isinstance(per.get(key), dict) else {}
        if isinstance(slot.get("duration_ms"), (int, float)):
            duration = float(slot["duration_ms"])
    if duration is None and agent_calls:
        duration = sum(float(c.get("duration_ms") or 0.0) for c in agent_calls)
    validation = latest.get("validation_outcome") if isinstance(latest, dict) else None
    if not validation and isinstance(record, dict):
        validation = "validated" if record.get("ok") else "failed"
    return {
        "attempts": attempts,
        "review": review_status,
        "duration_ms": duration,
        "validation": validation,
        "calls": len(agent_calls),
        "stage": stage,
    }


def _render_agent_card(key: str, name: str, role: str, side_tone: str,
                       status: str, details: dict) -> None:
    with st.container(border=True):
        st.markdown(f"**{esc(name)}**")
        st.caption(role)
        side_label = {
            "defense": "Defense",
            "prosecution": "Prosecution",
            "gold": "Independent lens",
        }.get(side_tone, "Panel")
        components.badge(side_label, side_tone)
        components.badge(status, _status_tone(status))
        attempts = details["attempts"]
        duration = details["duration_ms"]
        started = (
            attempts is not None
            or bool(details.get("calls"))
            or details["review"] != "not recorded"
            or details["validation"] is not None
            or status != "Waiting"
        )
        if not started:
            st.caption("Waiting for execution — technical details appear only after a real run.")
            return
        st.caption(
            f"Stage: {details['stage']} · Attempts: {attempts if attempts is not None else '—'} · "
            f"Review: {details['review']}"
        )
        st.caption(
            f"Validation: {details['validation'] or '—'} · Duration: "
            f"{f'{duration:.2f} ms' if isinstance(duration, (int, float)) else '—'} · "
            f"Recorded calls: {details['calls']}"
        )


def render_courtroom() -> None:
    state = st.session_state
    components.eyebrow("Live execution")
    st.header("Live Courtroom")
    st.caption(
        "Execution happens only when the operator activates a run button on this page. "
        "Navigation and reruns never start a trial or duplicate an existing one."
    )

    limits, limit_error = current_limits()
    if limit_error:
        st.error(f"Server-side execution limits are invalid: {limit_error}")
    limits_text = (
        f"Standard trial minimum: {MIN_STANDARD_MODEL_CALLS} model calls (4 advocates + 3 judges); "
        f"enhanced review minimum: {MIN_ENHANCED_MODEL_CALLS}. "
        f"Server caps: {limits.max_model_calls if limits else 'unavailable'} calls and "
        f"{limits.max_retries if limits else 'unavailable'} bounded retries "
        f"(hard retry bound {MAX_BOUNDED_RETRIES})."
    )
    st.info(limits_text)

    status = state.get("trial_status", "idle")
    running = status == "running" or bool(state.get("_trial_in_progress"))

    # --- Academic execution version selector (separate from provider mode) ---
    st.subheader("Academic execution version")
    version_labels = [VERSION_LABELS["single_llm"], VERSION_LABELS["multi_llm"]]
    widget_version = _version_key(st.session_state.get("execution_version_ui"))
    stored_version = state.get("_selected_execution_version")
    current_version = stored_version or widget_version or "single_llm"
    default_index = 0 if current_version in (None, "single_llm") else 1
    selected_label = st.radio(
        "Execution version",
        version_labels,
        index=default_index,
        key="execution_version_ui",
        horizontal=True,
        help="Version 1 uses one model for all seven participants; Version 2 uses seven distinct models.",
    )
    selected_version = _version_key(selected_label)
    if selected_version != stored_version:
        select_execution_version(selected_version)
        current_version = selected_version

    # --- Provider mode (existing) ---
    st.subheader("Execution mode")
    st.radio(
        "Choose provider",
        [PROVIDER_MOCK, PROVIDER_FREE, PROVIDER_LIVE],
        key="provider_choice",
        horizontal=True,
    )
    is_live = state.get("provider_choice") == PROVIDER_LIVE
    is_free = state.get("provider_choice") == PROVIDER_FREE
    private_ready = False
    st.caption(
        "Offline mock demonstration: deterministic simulated mock outputs; no network or "
        "credentials. Live provider: uses server-configured provider settings and may incur cost."
    )
    secrets = tribunal_ui_state.server_secrets()

    def _run(version: str, provider: str, confirmed_flag: bool) -> None:
        """Execute the selected version with the selected provider mode."""
        select_execution_version(version)
        from .state import execute_trial
        execute_trial(provider, confirmed=confirmed_flag, execution_version=version)
        st.rerun()
    if is_live:
        disclosure = live_config_disclosure(secrets=secrets)
        try:
            assert_live_execution_allowed(llm.config_lookup("TRIBUNAL_OPERATOR_ID", secrets=secrets),
                                          secrets=secrets)
            private_ready = disclosure["configured"] and limits and limits.max_model_calls >= MIN_ENHANCED_MODEL_CALLS
        except llm.LLMError:
            pass
        if not private_ready:
            st.info("Private execution unavailable. Configure an authorized operator, provider and sufficient budget, or use the offline demonstration.")
        st.caption(
            "Effective server-selected provider: "
            f"{disclosure.get('provider', 'unavailable')} · model: "
            f"{disclosure.get('model', 'unavailable')} · live enabled server-side: "
            f"{'yes' if disclosure.get('live_enabled') else 'no (disabled by default)'}."
        )
        if disclosure.get("note"):
            st.caption(str(disclosure["note"]))
        st.warning(
            "Live provider selected. No live request is sent until you explicitly confirm below "
            "and press the enabled live run button. Credentials are never displayed in the browser. "
            f"An enhanced private trial makes at least {MIN_ENHANCED_MODEL_CALLS} model calls before retries "
            "(subject to server caps) and may incur provider charges; this app does not estimate "
            "costs or guarantee provider availability."
        )

    # --- Version-aware readiness + model assignment dashboard ---
    assignment = _version_assignment(secrets, current_version)
    st.markdown("---")
    _render_readiness_panel(assignment["status"], assignment["reason"])
    _render_assignment_dashboard(assignment)

    # --- Confirmation ---
    st.checkbox(
        "I confirm I want this session to send live provider calls for a full Tribunal trial "
        f"(at least {MIN_ENHANCED_MODEL_CALLS} calls before retries, subject to server caps).",
        key="confirm_live",
        on_change=_sync_confirmation,
        disabled=not is_live or running,
    )
    confirmed = bool(state.get("live_confirmed")) and bool(state.get("confirm_live"))
    if is_free:
        accepted = st.checkbox("Confirm use of public OpenRouter free requests", key="confirm_free")
        readiness, why = public_free.readiness(
            secrets, confirmed=accepted, cooldown_until=state.get("_free_until", 0),
            version=current_version,
        )
        try:
            config = public_free.Settings.load(secrets, env={}, version=current_version)
            st.caption(
                f"OpenRouter · mode: live · {config.model} · public policy is server-selected · "
                f"minimum {MIN_STANDARD_MODEL_CALLS} calls · maximum {config.limits.max_model_calls} "
                f"· one trial at a time · 15 requests/minute. Free-model availability is not guaranteed."
            )
        except public_free.PublicError:
            st.caption(f"OpenRouter · mode: live · public free-only or authorized hybrid · minimum {MIN_STANDARD_MODEL_CALLS} calls; no requests authorized.")
        st.info(
            f"{readiness}: {why} Remaining provider quota is unknown. Free models may be unavailable."
        )
        free_run_clicked = st.button(
            "Run free live Tribunal",
            key="run_free",
            disabled=readiness != "Ready" or running,
            width="stretch",
        )
        if free_run_clicked and not running:
            _run(current_version, "public_free", accepted)
    if not is_live and state.get("live_confirmed"):
        st.caption("Live confirmation is inactive while the offline mock demonstration is selected.")

    # --- Version-specific execution buttons ---
    st.markdown("**Run the Tribunal**")
    cols = st.columns(2)
    version_ready = assignment["status"] == "Ready" and assignment["configured"]

    with cols[0]:
        v1_disabled = (
            running
            or current_version != "single_llm"
            or (is_free or is_live) and not version_ready
        )
        v1_clicked = st.button(
            "Run Version 1 (Single LLM)",
            key="run_version_1",
            disabled=v1_disabled,
            width="stretch",
            help="One model plays all seven participants.",
        )
    with cols[1]:
        v2_disabled = (
            running
            or current_version != "multi_llm"
            or (is_free or is_live) and not version_ready
            or (is_live and not is_free)
        )
        v2_clicked = st.button(
            "Run Version 2 (Seven LLMs)",
            key="run_version_2",
            disabled=v2_disabled,
            width="stretch",
            type="primary",
            help="Seven distinct models, one per participant.",
        )

    provider = "public_free" if is_free else ("openai" if is_live else "mock")

    # Determine the correct confirmation flag based on provider mode:
    # public free uses confirm_free; live provider uses live_confirmed + confirm_live.
    if provider == "public_free":
        run_confirmed = bool(state.get("confirm_free"))
    elif provider == "openai":
        run_confirmed = bool(state.get("live_confirmed")) and bool(state.get("confirm_live"))
    else:
        run_confirmed = False

    if v1_clicked and not running:
        _run("single_llm", provider, run_confirmed)
    if v2_clicked and not running:
        _run("multi_llm", provider, run_confirmed)

    # Preserve existing run buttons for backward compatibility, gated by the selected version.
    cols2 = st.columns(2)
    with cols2[0]:
        mock_clicked = st.button(
            "Run offline mock demonstration",
            key="run_mock",
            disabled=running,
            width="stretch",
        )
    with cols2[1]:
        live_clicked = st.button(
            "Run live Tribunal",
            key="run_live",
            type="primary",
            disabled=(not is_live or not confirmed or not private_ready or running),
            width="stretch",
        )

    if mock_clicked and not running:
        from .state import execute_trial
        execute_trial("mock", confirmed=False, execution_version=current_version)
        st.rerun()
    elif live_clicked and not running:
        from .state import execute_trial
        execute_trial("openai", confirmed=confirmed, execution_version=current_version)
        st.rerun()

    if state.get("error"):
        st.error(state["error"])
        category = state.get("error_category")
        if category:
            st.caption(f"Sanitized failure category: {category}. No completed report or results were published.")
        if state.get("audit_bundle"):
            st.download_button(
                "Download failed-run audit bundle (ZIP)",
                data=state["audit_bundle"],
                file_name=f"{CASE_ID}-failed-audit.zip",
                mime="application/zip",
                key="courtroom_failed_audit",
            )
        st.caption(
            "Failed or incomplete runs retain only available sanitized audit artifacts and partial "
            "role records. A failed live run is never silently replaced by mock output."
        )

    if status == "completed" and isinstance(state.get("result"), dict):
        mode = state.get("result_mode")
        demo_meta = state["result"].get("synthetic_demo")
        review_prov = state["result"].get("review_provenance")
        review_prov = review_prov if isinstance(review_prov, dict) else {}
        standard_review = state["result"].get("review_policy") == "standard_academic"
        display_review_type = "not_performed" if standard_review else review_prov.get("type", "not recorded")
        if mode == "mock" and isinstance(demo_meta, dict):
            st.warning(
                "Synthetic curated prewritten demonstration completed — fixed offline text, "
                "not live model generation, with zero provider calls. Deterministic validation "
                "and a simulated synthetic assignment review ran: this is not semantic approval, "
                "semantic truth is unverified and human verification was not performed."
            )
        elif mode == "mock":
            st.warning(
                "Offline mock demonstration completed — these arguments and rulings are simulated "
                "deterministic mock output, not live model output; the mock assignment review is "
                "simulated and not semantic approval, and human verification was not performed."
            )
        else:
            st.success("Live Tribunal completed. Each judge's verdict is reported separately.")
            st.caption(
                f"Effective provider: {mode} · "
                + ("semantic review: not performed" if standard_review else
                   f"assignment review: {'simulated synthetic (not semantic approval)' if review_prov.get('simulated') else 'model-generated (not independent human verification)'}")
                + " · human verification: not performed."
            )
        st.caption(
            f"Trial {state.get('trial_id')} · version: "
            f"{VERSION_LABELS.get(state.get('_selected_execution_version'), state.get('_selected_execution_version') or 'legacy')} · "
            f"mode: {mode_label(mode)} · "
            f"reviewed: {bool(state['result'].get('reviewed'))} · "
            f"review type: {display_review_type} · "
            f"semantic review: {'not performed' if standard_review else ('approved' if review_prov.get('semantic_approval') else 'not approved')} · "
            f"human verification: {review_prov.get('human_verification', 'not performed')} · "
            f"{len(state['result'].get('advocates', {}))} advocates · "
            f"{len(state['result'].get('judges', {}))} judges."
        )
        nav_cols = st.columns(2)
        with nav_cols[0]:
            st.button("Inspect arguments", key="courtroom_view_arguments",
                      on_click=_go, args=("Arguments",), width="stretch")
        with nav_cols[1]:
            st.button("Inspect judicial chamber", key="courtroom_view_chamber",
                      on_click=_go, args=("Judicial Chamber",), width="stretch")
    elif status == "failed":
        st.caption(
            "Trial failed. No aggregate results or report were published. Partial sanitized "
            "evidence is available in the Audit Inspector and via the bundle above."
        )

    events = state.get("events") if isinstance(state.get("events"), list) else []
    metrics = parse_session_json("metrics.json")
    call_log = session_call_log()
    advocates_records, judges_records = (None, None)
    from .state import session_role_records
    advocates_records, judges_records = session_role_records()

    # Real completed-stage progress only: count agent_completed ok events by stage.
    completed_adv = set()
    completed_judges = set()
    for event in events:
        if not isinstance(event, dict) or event.get("event") != "agent_completed" or not event.get("ok"):
            continue
        if event.get("stage") == "advocate" and event.get("agent") in ADVOCATES:
            completed_adv.add(event["agent"])
        elif event.get("stage") == "judge" and event.get("agent") in JUDGES:
            completed_judges.add(event["agent"])
    if events or status != "idle":
        total_completed = len(completed_adv) + len(completed_judges)
        st.progress(total_completed / 7.0 if total_completed <= 7 else 1.0)
        st.caption(
            f"Completed stages: {len(completed_adv)}/4 advocates · "
            f"{len(completed_judges)}/3 judges. Progress counts only completed stages."
        )

    st.subheader("Advocates")
    adv_cols = st.columns(2)
    for i, (key, profile) in enumerate(ADVOCATES.items()):
        agent_status = _agent_status(key, events, status)
        details = _agent_details(key, "advocate", events, call_log, metrics, advocates_records or {})
        role = f"{profile['side']} · speaks for {profile['speaks_for']}"
        with adv_cols[i % 2]:
            _render_agent_card(
                key, profile["name"], role,
                "defense" if profile["side"] == "Defense" else "prosecution",
                agent_status, details,
            )

    st.subheader("Judiciary")
    st.caption(
        "Judges wait until all four advocates pass structural validation and assignment "
        "review. Each judge sees the shared record and all four arguments in recorded order, "
        "never another judge's ruling."
    )
    judge_cols = st.columns(3)
    for i, (key, profile) in enumerate(JUDGES.items()):
        agent_status = _agent_status(key, events, status)
        details = _agent_details(key, "judge", events, call_log, metrics, judges_records or {})
        role = f"{profile['name']} · {profile['title']} ({profile['based_on']})"
        with judge_cols[i]:
            _render_agent_card(key, role, "Independent lens", "gold", agent_status, details)

    if events:
        with st.expander("Actual execution event log & call metadata", expanded=False):
            st.caption(
                "Captured from pipeline on_event callbacks and the sanitized call log. "
                "Events reflect actual lifecycle transitions only."
            )
            rows = []
            for event in events:
                if not isinstance(event, dict):
                    continue
                rows.append({
                    "timestamp": event.get("timestamp"),
                    "event": event.get("event"),
                    "stage": event.get("stage"),
                    "agent": event.get("agent"),
                    "attempt": event.get("attempt"),
                    "detail": ", ".join(
                        f"{k}={v}" for k, v in event.items()
                        if k not in ("event", "trial_id", "timestamp", "stage", "agent", "attempt")
                        and v is not None
                    ),
                })
            st.dataframe(rows, width="stretch", hide_index=True)
            if call_log:
                st.caption(
                    f"{len(call_log)} sanitized call log record(s) recorded. Full details and "
                    "prompt context are in the Audit Inspector."
                )
    elif status == "idle":
        # Show saved version results if any, otherwise empty state
        version_results = state.get("version_results") or {}
        if version_results:
            st.subheader("Saved trial results")
            st.caption(
                "Previously completed trials are preserved by version. "
                "Select a version to inspect its results."
            )
            version_options = list(version_results.keys())
            view_version = st.selectbox(
                "View results for version",
                version_options,
                key="view_version_ui",
                format_func=lambda v: VERSION_LABELS.get(v, v),
            )
            if view_version:
                vr = version_results[view_version]
                vr_result = vr.get("result", {})
                vr_mode = vr.get("result_mode", "unknown")
                vr_routing = vr_result.get("model_routing", {})
                st.caption(
                    f"Version: {VERSION_LABELS.get(view_version, view_version)} · "
                    f"Mode: {mode_label(vr_mode)} · "
                    f"Trial: {vr.get('trial_id', 'unavailable')}"
                )
                vr_nav_cols = st.columns(2)
                with vr_nav_cols[0]:
                    st.button("Inspect arguments", key="view_arguments",
                              on_click=_go, args=("Arguments",), width="stretch")
                with vr_nav_cols[1]:
                    st.button("Inspect judicial chamber", key="view_chamber",
                              on_click=_go, args=("Judicial Chamber",), width="stretch")
                if vr.get("audit_bundle"):
                    st.download_button(
                        "Download audit bundle (ZIP)",
                        data=vr.get("audit_bundle"),
                        file_name=f"{CASE_ID}-{view_version}-audit.zip",
                        mime="application/zip",
                        key="view_audit_bundle",
                        width="stretch",
                    )
        else:
            empty_state(
                "Courtroom is waiting",
                "No trial has been executed in this session. Use the offline mock demonstration "
                "or configure and explicitly confirm a live provider run above.",
            )

    _render_recorded_replay()


def _render_recorded_replay() -> None:
    """Read-only replay of approved, sanitized, completed live fixtures (no model calls)."""
    st.markdown("---")
    st.subheader("Recorded trial replay")
    st.caption(
        "Read-only viewer for approved, sanitized, genuinely generated live trials. Replay "
        "makes zero model calls and is distinct from the offline synthetic demonstration."
    )
    fixtures = recorded.load_approved_fixtures()
    if not fixtures:
        empty_state(
            "No approved recorded trials available",
            "No approved recorded trials are registered in fixtures/recorded/index.json yet. "
            "Only sanitized, completed live runs approved by the exercise leader are eligible "
            "for read-only replay. The offline synthetic demonstration above is not a recorded "
            "live trial.",
        )
        with st.expander("How to import an approved recorded trial", expanded=False):
            st.markdown(
                "1. Complete a genuine live trial with explicit operator confirmation.\n"
                "2. Sanitize the completed run (no credentials, private text or server paths).\n"
                "3. Have the exercise leader approve and record approval metadata.\n"
                "4. Place the run in a new directory under fixtures/recorded and register its "
                "manifest SHA-256 in fixtures/recorded/index.json."
            )
        return
    for fixture in fixtures:
        summary = fixture.get("summary") if isinstance(fixture.get("summary"), dict) else {}
        results = fixture.get("results") if isinstance(fixture.get("results"), dict) else {}
        trace = fixture.get("evidence_trace") if isinstance(fixture.get("evidence_trace"), dict) else {}
        isolation = fixture.get("isolation_report") if isinstance(fixture.get("isolation_report"), dict) else {}
        metrics = fixture.get("metrics") if isinstance(fixture.get("metrics"), dict) else {}
        with st.container(border=True):
            st.markdown(f"### Approved recorded trial · {esc(summary.get('title', summary.get('id', 'recorded run')))}")
            components.badge("Approved live fixture", "gold")
            components.badge("Read-only replay", "neutral")
            st.caption(
                f"Model: {esc(summary.get('model', 'unavailable'))} · Execution mode: "
                f"{esc(summary.get('execution_mode', 'live'))} · Reviewed: "
                f"{'yes' if summary.get('reviewed') else 'no'} · Status: "
                f"{esc(summary.get('status', 'unavailable'))} · Schema v"
                f"{esc(summary.get('schema_version', 'unavailable'))}"
            )
            st.caption(
                f"Trial {esc(summary.get('trial_id', 'unavailable'))} · Run "
                f"{esc(summary.get('run_id', 'unavailable'))} · Approved by "
                f"{esc(summary.get('approved_by', 'unavailable'))} on "
                f"{esc(summary.get('approved_at', 'unavailable'))} · "
                f"{esc(summary.get('source_note', ''))}"
            )
            st.caption(
                f"Recorded provider calls: {len(fixture.get('call_log') or [])} · Isolation checks: "
                f"{esc(isolation.get('overall_status', 'unavailable'))} · Token metadata: "
                + ("provider-reported" if isinstance(metrics.get("tokens"), dict)
                   and metrics["tokens"].get("available") is True else "unavailable — never estimated")
            )
            judges = results.get("judges") if isinstance(results.get("judges"), dict) else {}
            st.markdown("**Independent judicial verdicts (shown separately)**")
            cols = st.columns(3)
            for idx, key in enumerate(("kant", "mill", "arendt")):
                record = judges.get(key) if isinstance(judges.get(key), dict) else {}
                output = record.get("output") if isinstance(record.get("output"), dict) else {}
                with cols[idx]:
                    st.markdown(f"*{esc(record.get('name') or key.title())}*")
                    components.verdict_badge(str(output.get("verdict", "INVALID")))
                    st.caption(f"Doubt: {esc(output.get('doubt', 'unavailable'))}")
            advocates = results.get("advocates") if isinstance(results.get("advocates"), dict) else {}
            st.markdown("**Recorded advocacy positions**")
            for key in ("jon", "tyrion", "daenerys", "grey_worm"):
                record = advocates.get(key) if isinstance(advocates.get(key), dict) else {}
                output = record.get("output") if isinstance(record.get("output"), dict) else {}
                if output.get("position"):
                    st.markdown(
                        f"- **{esc(record.get('name') or key)}** "
                        f"({esc(record.get('side') or '')}): {esc(output.get('position'))}"
                    )
            trace_facts = trace.get("facts") if isinstance(trace.get("facts"), dict) else {}
            cited_ids = [fid for fid in FACTS if fid in trace_facts]
            if not cited_ids:
                cited_ids = list(FACTS.keys())
            st.markdown("**Original evidence trace**")
            st.caption("Recorded fact IDs: " + ", ".join(cited_ids))
            with st.expander("Evidence trace details (sanitized, read-only)", expanded=False):
                for fid in cited_ids:
                    entry = trace_facts.get(fid) if isinstance(trace_facts.get(fid), dict) else {}
                    title = FACT_TITLES.get(fid, "Agreed fact")
                    st.markdown(f"**{esc(fid)} — {esc(title)}**")
                    st.markdown(esc(entry.get("original_fact") or FACTS.get(fid, "")))
                    citing = entry.get("citing_agents") if isinstance(entry.get("citing_agents"), list) else []
                    st.caption("Citing agents: " + (", ".join(esc(a) for a in citing) if citing else "none recorded"))
            with st.expander("Provenance and audit metadata", expanded=False):
                st.json({
                    "approved_by": summary.get("approved_by"),
                    "approved_at": summary.get("approved_at"),
                    "manifest_sha256": summary.get("manifest_sha256"),
                    "prompt_version": summary.get("prompt_version"),
                    "advocate_model": summary.get("advocate_model"),
                    "judge_model": summary.get("judge_model"),
                    "schema_version": summary.get("schema_version"),
                    "isolation_status": isolation.get("overall_status", "unavailable"),
                })
