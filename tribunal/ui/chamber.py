"""Independent Judicial Chamber: three parallel lenses, never a merged ruling."""
from __future__ import annotations
from typing import Optional

import streamlit as st

from ..profiles import JUDGES
from . import components
from .components import empty_state, esc
from .courtroom import VERSION_LABELS
from .state import execute_trial


def _run_demo() -> None:
    execute_trial("mock", confirmed=False)


def _model_attribution(result: dict, key: str) -> str:
    """Return a sanitized model-attribution line for one participant, or empty."""
    routing = result.get("model_routing") if isinstance(result, dict) else None
    if not isinstance(routing, dict):
        return ""
    models = routing.get("participant_models") or {}
    model = models.get(key)
    identity = routing.get("identity_aggregate_status")
    distinct = routing.get("distinct_verified_participant_models")
    version = routing.get("execution_version")
    parts = []
    if model:
        parts.append(f"assigned model: {esc(model)}")
    if version:
        parts.append(f"version: {VERSION_LABELS.get(version, version)}")
    if identity:
        parts.append(f"identity: {esc(identity)}")
    if distinct is not None:
        parts.append(f"verified participants: {distinct}")
    if not parts:
        return ""
    return " · ".join(parts)


def _render_judge(key: str, record: dict, result: Optional[dict] = None) -> None:
    profile = JUDGES.get(key, {})
    name = record.get("name") or f"{profile.get('name', key)} - {profile.get('title', '')}"
    based_on = record.get("based_on") or profile.get("based_on", "")
    output = record.get("output") if isinstance(record.get("output"), dict) else None
    with st.container(border=True):
        st.markdown(f"### {esc(name)}")
        st.caption(f"Framework lens: {platform_name(based_on)} · {profile.get('main_focus', '')}")
        if result is not None:
            attribution = _model_attribution(result, key)
            if attribution:
                st.caption(attribution)
        if record.get("ok") is not True or output is None:
            components.verdict_badge("INVALID")
            st.warning("No valid ruling is available for this judge.")
            return
        verdict = output.get("verdict")
        components.verdict_badge(str(verdict))
        st.markdown(f"**Main principle:** {esc(output.get('main_principle', ''))}")
        st.markdown("**Reasons**")
        reasons = output.get("reasons") if isinstance(output.get("reasons"), list) else []
        for idx, reason in enumerate(reasons, 1):
            if not isinstance(reason, dict):
                continue
            st.markdown(f"**{idx}.** {esc(reason.get('reason', ''))}")
            facts = reason.get("facts") if isinstance(reason.get("facts"), list) else []
            if facts:
                st.caption("Evidence citations:")
                cols = st.columns(min(max(len(facts), 1), 4))
                for pos, fid in enumerate(facts):
                    label = fid if isinstance(fid, str) else repr(fid)
                    with cols[pos % len(cols)]:
                        components.citation_button(fid, f"judge_{key}_reason_{idx}_{label}", name)
        questions = output.get("questions")
        if isinstance(questions, list) and questions:
            st.caption("Assigned questions applied (five questions).")
            with st.expander("Assigned questions applied (five questions)", expanded=False):
                for q_idx, item in enumerate(questions, 1):
                    if not isinstance(item, dict):
                        continue
                    st.markdown(f"**Q{q_idx}.** {esc(item.get('question', ''))}")
                    st.markdown(f"*Answer:* {esc(item.get('answer', ''))}")
                    qfacts = item.get("facts") if isinstance(item.get("facts"), list) else []
                    if qfacts:
                        cols = st.columns(min(max(len(qfacts), 1), 4))
                        for pos, fid in enumerate(qfacts):
                            label = fid if isinstance(fid, str) else repr(fid)
                            with cols[pos % len(cols)]:
                                components.citation_button(fid, f"judge_{key}_question_{q_idx}_{label}", name)
        limits_application = output.get("limits_application")
        if isinstance(limits_application, str) and limits_application.strip():
            st.caption(f"Framework limits applied: {esc(limits_application)}")
        objection = output.get("strongest_objection") if isinstance(output.get("strongest_objection"), dict) else {}
        st.markdown("**Strongest objection**")
        st.markdown(f"*Objection:* {esc(objection.get('objection', ''))}")
        st.markdown(f"*Answer:* {esc(objection.get('answer', ''))}")
        st.markdown(f"**Doubt that could change the verdict:** {esc(output.get('doubt', ''))}")
        with st.expander(f"Framework & books — {based_on or 'assigned lens'}", expanded=False):
            st.markdown(f"**Lens focus:** {esc(profile.get('main_focus', ''))}")
            st.markdown(f"**What matters most:** {esc(profile.get('what_matters_most', ''))}")
            books = profile.get("books") if isinstance(profile.get("books"), list) else []
            for book in books:
                if isinstance(book, (list, tuple)) and len(book) >= 2:
                    st.markdown(f"- *{esc(book[0])}* — {esc(book[1])}")
            st.caption(f"Limits: {profile.get('limits', '')}")
        warnings = record.get("warnings") if isinstance(record.get("warnings"), list) else []
        if warnings:
            st.caption("Deterministic warnings (leads only): " + "; ".join(str(w) for w in warnings))


def platform_name(based_on: str) -> str:
    return {
        "Kant": "Kant · Duty and Right",
        "Mill": "Mill · Harm and Liberty",
        "Arendt": "Arendt · Power and Responsibility",
    }.get(based_on, based_on or "Unspecified")


def render_chamber() -> None:
    components.eyebrow("Independent judgment")
    st.header("Judicial Chamber")
    st.caption(
        "Three independent judicial lenses — Duty and Right (Kant), Harm and Liberty (Mill), "
        "Power and Responsibility (Arendt). Each judge's verdict is shown separately. No "
        "aggregate ruling is derived from the three panels."
    )
    result = st.session_state.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("judges"), dict):
        empty_state(
            "No rulings recorded yet",
            "Opening this page makes no model calls. Complete the offline synthetic "
            "demonstration or a confirmed live trial to inspect the three separate rulings.",
        )
        st.button(
            "Run offline synthetic demonstration",
            key="chamber_run_demo",
            type="primary",
            on_click=_run_demo,
        )
        return

    judges = result["judges"]
    demo_meta = result.get("synthetic_demo") if isinstance(result.get("synthetic_demo"), dict) else None
    if demo_meta:
        st.info(
            "Synthetic curated prewritten demonstration — fixed offline text, not live model "
            "generation or empirical evidence. Assignment review is simulated and not semantic "
            "approval; human verification was not performed. Verdicts remain separate."
        )
    cols = st.columns(3)
    rows = []
    for idx, key in enumerate(("kant", "mill", "arendt")):
        record = judges.get(key)
        with cols[idx]:
            if isinstance(record, dict):
                _render_judge(key, record, result)
                output = record.get("output") if isinstance(record.get("output"), dict) else {}
                rows.append({
                    "Judge": record.get("name", JUDGES.get(key, {}).get("name", key)),
                    "Verdict (separate)": output.get("verdict", "INVALID") if record.get("ok") else "INVALID",
                    "Doubt / decisive uncertainty": output.get("doubt", "") if record.get("ok") else "unavailable",
                })
            else:
                st.warning(f"No recorded ruling for {JUDGES.get(key, {}).get('name', key)}.")

    components.rule()
    st.subheader("Uncertainty comparison")
    st.caption(
        "Side-by-side comparison of each judge's own stated doubt. Verdicts remain separate; "
        "this table is a reading aid, not a combined decision."
    )
    st.dataframe(rows, width="stretch", hide_index=True)

    components.rule()
    st.subheader("Evidence cited by the chamber")
    components.fact_detail(st.session_state.get("selected_fact"), context="judicial reasoning")
