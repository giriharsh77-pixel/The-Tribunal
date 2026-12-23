"""Shared, safe presentation helpers.

All dynamic strings are escaped before any controlled HTML is emitted. Model
output is never passed to ``unsafe_allow_html`` unescaped.
"""
from __future__ import annotations

import html
from typing import Iterable, Optional

import streamlit as st

from ..facts import CASE_ID, FACT_TITLES, FACTS, SOURCE


def esc(value) -> str:
    """Escape HTML-sensitive characters while preserving readable quotes/apostrophes.

    Dynamic values are only placed in element text (never unquoted attributes), so
    escaping ``&``, ``<`` and ``>`` is sufficient and keeps text equivalents searchable.
    """
    text = "" if value is None else str(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


_TONES = {"neutral", "gold", "defense", "prosecution", "success", "warning", "danger"}


def badge(text: str, tone: str = "neutral") -> None:
    css = tone if tone in _TONES else "neutral"
    st.markdown(
        f'<span class="tribunal-badge {css}">{esc(text)}</span>',
        unsafe_allow_html=True,
    )


def verdict_badge(verdict: str) -> None:
    valid = verdict if verdict in ("JUSTIFIED", "NOT JUSTIFIED") else "INVALID"
    css = "tribunal-verdict" + (" not-justified" if valid == "NOT JUSTIFIED" else "")
    st.markdown(f'<span class="{css}">{esc(valid)}</span>', unsafe_allow_html=True)


def eyebrow(text: str) -> None:
    st.markdown(f'<div class="tribunal-eyebrow">{esc(text)}</div>',
                unsafe_allow_html=True)


def rule() -> None:
    st.markdown('<hr class="tribunal-rule" />', unsafe_allow_html=True)


def empty_state(title: str, body: str) -> None:
    st.markdown(
        '<div class="tribunal-empty">'
        f'<h3>{esc(title)}</h3><p>{esc(body)}</p>'
        '</div>',
        unsafe_allow_html=True,
    )


def meta_card(label: str, value: str) -> None:
    st.markdown(
        '<div class="tribunal-meta-card">'
        f'<div class="tribunal-meta-label">{esc(label)}</div>'
        f'<div class="tribunal-meta-value">{esc(value)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def citation_button(fid, key: str, context: str) -> None:
    def select():
        st.session_state.selected_fact = fid
        st.session_state["_active_citation"] = key

    st.button(str(fid), key=key, on_click=select, help=f"Inspect citation {fid}")
    if st.session_state.get("_active_citation") == key:
        fact_detail(fid, context=context)


def fact_detail(fact_id: Optional[str], *, context: str = "") -> None:
    """Render an interactive evidence reference resolution.

    Validity of the fact ID is kept separate from semantic support: the trace
    can prove F1-F8 exists, not that it supports a particular claim.
    """
    if not fact_id:
        st.caption("Select an evidence ID to inspect the agreed fact and its citation.")
        return
    if not isinstance(fact_id, str) or fact_id not in FACTS:
        st.warning(
            f"Unrecognised evidence citation {fact_id!r}. Only agreed record IDs F1-F8 resolve; "
            "deterministic citation validity is invalid. Semantic support is unverified."
        )
        return
    context_line = f" Referenced from: {esc(context)}." if context else ""
    title = FACT_TITLES.get(fact_id, "")
    title_html = f"<br><strong>{esc(fact_id)} \u2014 {esc(title)}</strong>" if title else f"<strong>{esc(fact_id)}</strong>"
    st.markdown(
        '<div class="tribunal-quote">'
        f'{title_html}<br>{esc(FACTS[fact_id])}'
        f'<div class="tribunal-small">Source: {esc(SOURCE)}. '
        f'{context_line}</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Citation validity: the fact ID exists in the agreed record. Semantic support: "
        "unverified — deterministic validation cannot prove that this fact supports a claim."
    )


def bullet_list(items: Iterable[str]) -> None:
    for item in items:
        st.markdown(f"- {esc(item)}")
