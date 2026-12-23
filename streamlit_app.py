"""Tribunal web entry point (Streamlit).

Startup and coordination only: theme, session state, sidebar and the active
section. All model execution stays behind explicit operator actions in the
Live Courtroom / dossier action safeguards.
"""
from __future__ import annotations

import streamlit as st

from tribunal.ui.audit_inspector import render_audit_inspector
from tribunal.ui.arguments import render_arguments
from tribunal.ui.chamber import render_chamber
from tribunal.ui.courtroom import render_courtroom
from tribunal.ui.dossier import render_dossier
from tribunal.ui.research import render_research
from tribunal.ui.sidebar import render_sidebar
from tribunal.ui.state import apply_pending_navigation, execute_trial, init_state
from tribunal.ui.theme import apply_theme


def execute(provider: str, *, confirmed: bool = False) -> bool:
    """Backward-compatible guarded execution hook used by offline tests."""
    return execute_trial(provider, confirmed=confirmed)


def main() -> None:
    st.set_page_config(
        page_title="Tribunal · Jon Snow",
        page_icon="⚖",
        layout="wide",
        initial_sidebar_state="auto",
    )
    init_state()
    apply_pending_navigation()
    apply_theme()
    render_sidebar()

    page = st.session_state.get("nav", "Case Dossier")
    if page != "Arguments":
        st.session_state["_evidence_browser"] = False
    if page == "Case Dossier":
        render_dossier()
    elif page == "Live Courtroom":
        render_courtroom()
    elif page == "Arguments":
        render_arguments()
    elif page == "Judicial Chamber":
        render_chamber()
    elif page == "Research Lab":
        render_research()
    elif page == "Audit Inspector":
        render_audit_inspector()
    else:
        st.session_state["nav"] = "Case Dossier"
        render_dossier()


if __name__ == "__main__":
    main()
