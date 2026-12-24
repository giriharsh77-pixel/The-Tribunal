"""Advocate arguments section with interactive evidence references."""
from __future__ import annotations

from typing import Optional

import streamlit as st

from ..facts import FACT_TITLES, FACTS, SOURCE
from ..profiles import ADVOCATES
from . import components
from .components import empty_state, esc
from .courtroom import VERSION_LABELS
from .state import execute_trial


def evidence_fact(fact_id) -> Optional[str]:
    """Resolve only agreed record IDs F1-F8; everything else is unresolved."""
    if not isinstance(fact_id, str):
        return None
    return FACTS.get(fact_id)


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


def _run_demo() -> None:
    execute_trial("mock", confirmed=False)


def _render_fact_buttons(key: str, index: int, facts, context: str) -> None:
    valid_ids = [f for f in facts] if isinstance(facts, list) else []
    if not valid_ids:
        st.caption("No evidence citation recorded for this point.")
        return
    st.caption("Evidence references (select to inspect the agreed fact):")
    cols = st.columns(min(max(len(valid_ids), 1), 4))
    for pos, fid in enumerate(valid_ids):
        label = fid if isinstance(fid, str) else repr(fid)
        with cols[pos % len(cols)]:
            components.citation_button(fid, f"evidence_{key}_{index}_{label}", context)


def _render_optional_structured(key: str, output: dict) -> None:
    tone = output.get("tone")
    if isinstance(tone, str) and tone.strip():
        st.caption(f"Assigned tone: {esc(tone)}")
    admissions = output.get("admissions")
    if isinstance(admissions, list) and admissions:
        st.markdown("**Mandatory admissions**")
        for idx, item in enumerate(admissions, 1):
            if not isinstance(item, dict):
                continue
            text = item.get("admission")
            if isinstance(text, str) and text.strip():
                st.markdown(f"- {esc(text)}")
                _render_fact_buttons(f"{key}_admission", idx, item.get("facts"), "admission")
    questions = output.get("open_questions")
    if isinstance(questions, list) and questions:
        with st.expander("Responses to the six agreed open questions", expanded=False):
            for idx, item in enumerate(questions, 1):
                if not isinstance(item, dict):
                    continue
                name = item.get("name")
                response = item.get("response")
                if isinstance(name, str) and isinstance(response, str):
                    st.markdown(f"**{esc(name)}:** {esc(response)}")
                    _render_fact_buttons(f"{key}_open", idx, item.get("facts"), "open question")


def _render_advocate(key: str, record: dict, result: Optional[dict] = None) -> None:
    profile = ADVOCATES.get(key, {})
    name = record.get("name") or profile.get("name") or key
    side = record.get("side") or profile.get("side") or "Unknown side"
    with st.container(border=True):
        st.markdown(f"### {esc(name)}")
        components.badge(side, "defense" if side == "Defense" else "prosecution")
        if result is not None:
            attribution = _model_attribution(result, key)
            if attribution:
                st.caption(attribution)
        output = record.get("output") if isinstance(record.get("output"), dict) else None
        if record.get("ok") is not True or output is None:
            st.warning("No valid argument is available for this advocate.")
            return
        st.markdown(f"**Position:** {esc(output.get('position', ''))}")
        st.markdown("**Three points**")
        points = output.get("argument") if isinstance(output.get("argument"), list) else []
        for index, point in enumerate(points, 1):
            if not isinstance(point, dict):
                continue
            st.markdown(f"**{index}.** {esc(point.get('point', ''))}")
            _render_fact_buttons(key, index, point.get("facts"), f"{name} point {index}")
        _render_optional_structured(key, output)
        st.markdown("**Strongest opposing argument**")
        against = output.get("strongest_against") if isinstance(output.get("strongest_against"), dict) else {}
        st.markdown(f"*Opposing statement:* {esc(against.get('statement', ''))}")
        st.markdown(f"*Response:* {esc(against.get('answer', ''))}")
        st.markdown(f"**Doubt:** {esc(output.get('doubt', ''))}")
        closing = str(output.get("closing", ""))
        word_count = len(closing.split())
        st.markdown(f"**Closing ({word_count} words):** {esc(closing)}")
        attempts = record.get("attempts") if isinstance(record.get("attempts"), list) else []
        meta = []
        if attempts:
            meta.append(f"{len(attempts)} generation attempt(s)")
        review = record.get("attempts", [{}])[-1].get("pack_review") if attempts and isinstance(attempts[-1], dict) else None
        if isinstance(review, dict):
            meta.append("assignment review: " + ("passed" if review.get("ok") else "failed"))
        if meta:
            st.caption(" · ".join(meta))
        warnings = record.get("warnings") if isinstance(record.get("warnings"), list) else []
        if warnings:
            st.caption("Deterministic warnings (leads only, not semantic proof): " + "; ".join(str(w) for w in warnings))
        if key not in ADVOCATES:
            st.caption("Unrecognised agent key in saved output.")


def _render_comparison(result: dict) -> None:
    advocates = result.get("advocates") if isinstance(result.get("advocates"), dict) else {}
    with st.expander("Opposing comparison view", expanded=False):
        st.caption(
            "Side-by-side comparison of the four recorded arguments. No merged position or "
            "ranking is derived."
        )
        for key in ("jon", "tyrion", "daenerys", "grey_worm"):
            record = advocates.get(key)
            if not isinstance(record, dict) or record.get("ok") is not True:
                continue
            output = record.get("output") if isinstance(record.get("output"), dict) else {}
            name = record.get("name") or ADVOCATES.get(key, {}).get("name", key)
            side = record.get("side") or ADVOCATES.get(key, {}).get("side", "")
            st.markdown(f"**{esc(name)} ({esc(side)})** — {esc(output.get('position', ''))}")


def render_arguments() -> None:
    if st.session_state.get("_evidence_browser"):
        st.header("Evidence browser")
        fid = st.selectbox("Agreed fact", list(FACTS), key="browser_fact")
        components.fact_detail(fid, context="agreed record")
        if st.button("Return to arguments", key="close_evidence"):
            st.session_state["_evidence_browser"] = False
            st.rerun()
        return
    components.eyebrow("Recorded advocacy")
    st.header("Arguments")
    st.caption(
        "Defense: Jon Snow and Tyrion Lannister · Prosecution: Daenerys Targaryen and "
        "Grey Worm. Labels and roles come from the structured role output; predictions, "
        "counterfactuals or interpretations are shown only where metadata exists."
    )
    result = st.session_state.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("advocates"), dict):
        empty_state(
            "No arguments recorded yet",
            "Opening this page makes no model calls. Run the offline synthetic demonstration "
            "or an explicitly confirmed live Tribunal to record the four arguments.",
        )
        st.button(
            "Run offline synthetic demonstration",
            key="arguments_run_demo",
            type="primary",
            on_click=_run_demo,
        )
        components.fact_detail(st.session_state.get("selected_fact"), context="evidence browser")
        with st.expander("Inspect the agreed record F1–F8", expanded=False):
            for fid, fact in FACTS.items():
                title = FACT_TITLES.get(fid, "Agreed fact")
                st.markdown(f"**{esc(fid)} — {esc(title)}**")
                st.markdown(esc(fact))
        return

    advocates = result["advocates"]
    st.caption(f"Trial {result.get('trial_id', 'unknown')} · recorded output only")
    demo_meta = result.get("synthetic_demo") if isinstance(result.get("synthetic_demo"), dict) else None
    if demo_meta:
        st.info(
            "Synthetic curated prewritten demonstration — fixed offline text, not live model "
            "generation or empirical evidence."
        )
    for group_title, keys in (
        ("Defense", ("jon", "tyrion")),
        ("Prosecution", ("daenerys", "grey_worm")),
    ):
        st.subheader(group_title)
        cols = st.columns(2)
        for idx, key in enumerate(keys):
            record = advocates.get(key)
            with cols[idx % 2]:
                if isinstance(record, dict):
                    _render_advocate(key, record, result)
                else:
                    st.warning(f"No recorded output for {ADVOCATES.get(key, {}).get('name', key)}.")

    components.rule()
    st.subheader("Evidence reference inspector")
    components.fact_detail(
        st.session_state.get("selected_fact"),
        context="advocate argument",
    )
    with st.expander("All agreed facts F1–F8", expanded=False):
        for fid, fact in FACTS.items():
            title = FACT_TITLES.get(fid, "Agreed fact")
            st.markdown(f"**{esc(fid)} — {esc(title)}**")
            st.markdown(esc(fact))
            st.caption(f"Source: {SOURCE} · Semantic support unverified.")

    _render_comparison(result)
