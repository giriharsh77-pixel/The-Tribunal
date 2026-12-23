"""Sidebar identity, mode, trial status, navigation and audit download."""
from __future__ import annotations

import streamlit as st

from ..facts import CASE_ID
from . import components
from .components import esc
from .state import NAV_PAGES, PROVIDER_LIVE, PROVIDER_FREE, PROVIDER_MOCK, is_live_mode, mode_label, reset_trial


def render_sidebar() -> None:
    state = st.session_state
    with st.sidebar:
        st.markdown('<div class="tribunal-sidebar-brand">THE TRIBUNAL</div>', unsafe_allow_html=True)
        st.markdown('<div class="tribunal-sidebar-sub">TRB-JS-001 · Interactive courtroom</div>', unsafe_allow_html=True)
        components.rule()

        status = state.get("trial_status", "idle")
        mode = state.get("result_mode")
        if status == "completed":
            mode_text = mode_label(mode)
        elif status == "failed":
            mode_text = f"{mode_label(mode)} · failed"
        elif status == "running":
            mode_text = f"{mode_label(mode)} · running"
        else:
            selected = state.get("provider_choice")
            if selected == PROVIDER_FREE:
                mode_text = "Public free-only live (OpenRouter) · not run yet"
            elif selected == PROVIDER_LIVE:
                mode_text = "Live provider · not run yet"
            else:
                mode_text = f"{mode_label('mock')} · not run yet"
        trial_id = state.get("trial_id") or "Not available"
        rows = [
            ("Case", CASE_ID),
            ("Current mode", mode_text),
            ("Trial status", status.capitalize()),
            ("Trial ID", trial_id),
        ]
        body = "".join(
            f'<div class="tribunal-sidebar-row"><span class="tribunal-sidebar-label">{esc(k)}</span>'
            f'<span class="tribunal-sidebar-value">{esc(v)}</span></div>'
            for k, v in rows
        )
        st.markdown(f'<div class="tribunal-sidebar-card">{body}</div>', unsafe_allow_html=True)

        if mode == "mock" and status in ("completed", "failed"):
            st.warning(
                "Offline mock demonstration — simulated output, not live model output. Mock "
                "assignment review is not semantic approval; human verification not performed."
            )
        elif is_live_mode(mode) and status == "completed":
            st.info(
                "Live provider run — inspect provider/model provenance and audit downloads. "
                "Assignment review is not human verification."
            )
        elif status == "failed":
            st.error(f"Last run failed ({state.get('error_category') or 'unknown'}). No report published.")

        st.markdown("**Navigation**")
        st.radio("Sections", NAV_PAGES, key="nav", label_visibility="collapsed")

        components.rule()
        if state.get("audit_bundle"):
            mode_slug = mode or "run"
            st.download_button(
                "Download audit bundle (ZIP)",
                data=state.audit_bundle,
                file_name=f"{CASE_ID}-{mode_slug}-audit.zip",
                mime="application/zip",
                key="sidebar_audit_bundle",
                width="stretch",
            )
        else:
            st.caption("Audit bundle available after an executed trial (completed or failed).")

        st.button(
            "Start new trial",
            key="new_trial_sidebar",
            on_click=reset_trial,
            width="stretch",
        )
        st.caption("New trial clears this session only; historical artifacts are never modified.")
