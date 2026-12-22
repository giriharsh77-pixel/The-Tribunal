"""Independent Judicial Chamber: three parallel lenses, never a merged ruling."""
from __future__ import annotations

import streamlit as st

from ..profiles import JUDGES
from . import components
from .components import empty_state, esc


def _select_fact(fact_id: str) -> None:
    st.session_state.selected_fact = fact_id


def _render_judge(key: str, record: dict) -> None:
    profile = JUDGES.get(key, {})
    name = record.get("name") or f"{profile.get('name', key)} - {profile.get('title', '')}"
    based_on = record.get("based_on") or profile.get("based_on", "")
    output = record.get("output") if isinstance(record.get("output"), dict) else None
    with st.container(border=True):
        st.markdown(f"### {esc(name)}")
        st.caption(f"Framework lens: {platform_name(based_on)} · {profile.get('main_focus', '')}")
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
                        st.button(
                            label,
                            key=f"judge_{key}_reason_{idx}_{label}",
                            on_click=_select_fact,
                            args=(fid if isinstance(fid, str) else "",),
                            help=f"Inspect citation {label}",
                        )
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
            "Complete a mock demonstration or confirmed live trial to inspect the three "
            "separate judicial rulings. Opening this page makes no model calls.",
        )
        return

    judges = result["judges"]
    cols = st.columns(3)
    rows = []
    for idx, key in enumerate(("kant", "mill", "arendt")):
        record = judges.get(key)
        with cols[idx]:
            if isinstance(record, dict):
                _render_judge(key, record)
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
