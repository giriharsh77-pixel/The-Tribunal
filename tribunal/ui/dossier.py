"""Evidence-first Case Dossier opening page."""
from __future__ import annotations

import streamlit as st

from ..facts import (
    CASE_ID,
    EVIDENCE_RULES,
    FACTS,
    JUDGE_NOTE,
    NOT_ALLOWED_EVIDENCE,
    OPEN_QUESTIONS,
    QUESTION,
    SOURCE,
    TYPE_OF_JUDGMENT,
    WHAT_HAPPENED,
)
from ..profiles import ADVOCATES, JUDGES
from . import components
from .components import esc
from .state import PROVIDER_LIVE, execute_trial, navigate, request_navigation


def _explore_evidence() -> None:
    st.session_state.selected_fact = "F1"
    request_navigation("Arguments")


def _configure_live() -> None:
    request_navigation("Live Courtroom")
    st.session_state.provider_choice = PROVIDER_LIVE
    st.session_state.live_confirmed = False
    st.session_state.confirm_live = False


def render_dossier() -> None:
    st.markdown('<div class="tribunal-eyebrow">Case Dossier</div>', unsafe_allow_html=True)
    st.title("THE TRIBUNAL")
    st.markdown(
        '<div class="tribunal-subtitle">Seven perspectives. One case. Three independent judgments.</div>',
        unsafe_allow_html=True,
    )
    components.rule()
    st.caption(f"Case {CASE_ID} · Jon Snow (Defendant) · Daenerys Targaryen (Deceased)")

    cols = st.columns(4)
    with cols[0]:
        components.meta_card("Case ID", CASE_ID)
    with cols[1]:
        components.meta_card("Defendant", "Jon Snow")
    with cols[2]:
        components.meta_card("Deceased", "Daenerys Targaryen")
    with cols[3]:
        components.meta_card("Record source", "HBO series through S8E6")

    st.subheader("The question")
    st.markdown(f'<div class="tribunal-question">{esc(QUESTION)}</div>', unsafe_allow_html=True)
    st.markdown(f"**What happened:** {esc(WHAT_HAPPENED)}")
    st.markdown(f"**Moral and political scope:** {esc(TYPE_OF_JUDGMENT)}")
    st.markdown(
        "**Decision-time rule:** Judge Jon by what he could reasonably know at that moment, "
        "not later events or hindsight. " + esc(EVIDENCE_RULES[0])
    )
    st.caption(f"Charge-sheet source: {SOURCE}")

    components.rule()
    st.header("Agreed factual record")
    st.caption(
        "F1–F8 are the agreed record. Each card expands to its original fact text. "
        "Historical and later events are not used as justification."
    )
    for fid, fact in FACTS.items():
        with st.expander(f"{fid} — Agreed fact", expanded=False):
            st.markdown(esc(fact))
            st.caption(f"Source: {SOURCE}")
            st.caption("Deterministic citation checks confirm this ID exists; semantic support remains unverified.")

    components.rule()
    st.header("Open questions")
    for name, question in OPEN_QUESTIONS.items():
        st.markdown(f"**{esc(name)}:** {esc(question)}")

    components.rule()
    st.header("Participants")
    st.markdown("#### Defense advocates")
    defense = ["jon", "tyrion"]
    cols = st.columns(2)
    for i, key in enumerate(defense):
        profile = ADVOCATES[key]
        with cols[i]:
            components.meta_card(profile["name"], f"{profile['tagline']} · {profile['side']} · speaks for {profile['speaks_for']}")
    st.markdown("#### Prosecution advocates")
    prosecution = ["daenerys", "grey_worm"]
    cols = st.columns(2)
    for i, key in enumerate(prosecution):
        profile = ADVOCATES[key]
        with cols[i]:
            components.meta_card(profile["name"], f"{profile['tagline']} · {profile['side']} · speaks for {profile['speaks_for']}")
    st.markdown("#### Judicial panel")
    cols = st.columns(3)
    for i, (key, profile) in enumerate(JUDGES.items()):
        with cols[i]:
            components.meta_card(
                f"{profile['name']} — {profile['title']}",
                f"Lens based on {profile['based_on']} · three books · independent ruling",
            )

    components.rule()
    st.header("Three frameworks and source references")
    st.caption(
        "Each judge applies the assigned lens as an analytical framework. These are fictional "
        "applications, not claims about what any historical author would personally decide."
    )
    for key, profile in JUDGES.items():
        with st.expander(f"{profile['name']} · {profile['title']} ({profile['based_on']})", expanded=False):
            st.markdown(f"**Focus:** {esc(profile['main_focus'])}")
            st.markdown(f"**What matters most:** {esc(profile['what_matters_most'])}")
            for book in profile.get("books", []):
                if isinstance(book, (list, tuple)) and len(book) >= 2:
                    st.markdown(f"- *{esc(book[0])}* — {esc(book[1])}")
            st.caption(f"Limits: {profile.get('limits', '')}")

    components.rule()
    st.subheader("Evidence boundaries")
    st.markdown("**Allowed sources:** agreed charge sheet F1–F8 and the HBO TV series through S8E6, limited at the decision moment.")
    st.markdown(f"**Not allowed unless the exercise leader clearly authorises them:** {esc(NOT_ALLOWED_EVIDENCE)}")
    st.caption(f"Note to judges: {JUDGE_NOTE}")

    components.rule()
    st.subheader("Begin")
    st.caption(
        "Opening this dossier makes no model calls. The mock demonstration is offline and "
        "simulated; live execution requires explicit confirmation."
    )
    cols = st.columns(3)
    with cols[0]:
        if st.button("Run offline demonstration", key="dossier_run_mock", type="primary"):
            execute_trial("mock", confirmed=False)
            navigate("Live Courtroom")
    with cols[1]:
        st.button("Explore evidence", key="dossier_explore_evidence", on_click=_explore_evidence)
    with cols[2]:
        st.button("Configure live Tribunal", key="dossier_configure_live", on_click=_configure_live)
