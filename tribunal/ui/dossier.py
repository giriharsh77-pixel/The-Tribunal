"""Evidence-first Case Dossier opening page."""
from __future__ import annotations

import streamlit as st
import json
import hashlib

from .. import public_free
from ..charge_sheet import (
    MAX_UPLOAD_BYTES, canonical_json, official_charge_sheet, submission_record,
    parse_json_no_duplicates, validate_charge_sheet,
)
from ..facts import (
    CASE_ID,
    EVIDENCE_RULES,
    FACT_TITLES,
    FACTS,
    JUDGE_NOTE,
    NOT_ALLOWED_EVIDENCE,
    OPEN_QUESTIONS,
    QUESTION,
    SOURCE,
    TYPE_OF_JUDGMENT,
    WHAT_HAPPENED,
)
from ..profiles import ADVOCATES, BIBLIOGRAPHY, JUDGES
from . import components
from .components import esc
from .courtroom import VERSION_LABELS, VERSION_STATS, VERSION_SUBTITLES
from .state import (
    PROVIDER_FREE,
    PROVIDER_LIVE,
    execute_trial,
    request_navigation,
    select_execution_version,
    server_secrets,
)


def _explore_evidence() -> None:
    st.session_state.selected_fact = "F1"
    st.session_state["_evidence_browser"] = True
    request_navigation("Arguments")


def _configure_live() -> None:
    request_navigation("Live Courtroom")
    st.session_state.provider_choice = PROVIDER_LIVE
    st.session_state.live_confirmed = False
    st.session_state.confirm_live = False


def _run_demo() -> None:
    execute_trial("mock", confirmed=False)
    request_navigation("Live Courtroom")


def _configure_version(version: str) -> None:
    """Pre-select an academic execution version and open the Live Courtroom.

    Changing the version clears stale confirmations and results so a Version 1
    setup never leaks into a Version 2 run.
    """
    select_execution_version(version)
    st.session_state.provider_choice = PROVIDER_FREE
    st.session_state.live_confirmed = False
    st.session_state.confirm_live = False
    st.session_state.confirm_free = False
    request_navigation("Live Courtroom")


def _submit_charge_sheet(sheet, method: str) -> None:
    valid, errors, normalized = validate_charge_sheet(sheet)
    if not valid:
        st.session_state["_charge_sheet_errors"] = errors
        st.session_state.charge_sheet_submission = None
        return
    st.session_state.charge_sheet_submission = submission_record(normalized, method)
    st.session_state["_charge_sheet_errors"] = []


def _invalidate_charge_sheet() -> None:
    st.session_state.charge_sheet_submission = None
    st.session_state["_charge_sheet_errors"] = []
    st.session_state.live_confirmed = False
    st.session_state.confirm_live = False
    st.session_state.confirm_free = False
    st.session_state["_charge_sheet_upload_fingerprint"] = None


def _charge_sheet_method_changed() -> None:
    _invalidate_charge_sheet()



def render_dossier() -> None:
    if st.session_state.pop("_charge_sheet_reset_pending", False):
        st.session_state["charge_sheet_method"] = "Use official Jon Snow charge sheet"
        st.session_state["_charge_sheet_upload_widget_version"] = (
            st.session_state.get("_charge_sheet_upload_widget_version", 0) + 1
        )
    st.markdown('<div class="tribunal-eyebrow">Case Dossier</div>', unsafe_allow_html=True)
    st.title("THE TRIBUNAL")
    st.markdown(
        '<div class="tribunal-subtitle">Seven perspectives. One case. Three independent judgments.</div>',
        unsafe_allow_html=True,
    )
    st.caption(f"{CASE_ID} · Jon Snow (Defendant) · Daenerys Targaryen (Deceased)")
    components.rule()

    st.subheader("The question")
    st.markdown(f'<div class="tribunal-question">{esc(QUESTION)}</div>', unsafe_allow_html=True)

    cols = st.columns(4)
    for col, (label, value) in zip(cols, (
        ("Advocates", "4 advocates"),
        ("Judges", "3 judges"),
        ("Agreed facts", "8 agreed facts"),
        ("Open questions", "6 open questions"),
    )):
        with col:
            components.meta_card(label, value)

    st.subheader("Execution versions")
    st.caption(
        "Two academic execution versions share one case, one pipeline and one set of "
        "evidence rules. They differ only in which model plays each participant."
    )
    secrets = server_secrets()
    try:
        readiness_report = public_free.version_readiness(
            secrets, confirmed=False, cooldown_until=0, env={},
        )
    except public_free.PublicError:
        readiness_report = {
            "single_llm": {"status": "Configuration required", "ready": False, "reason": "Public free lane not configured."},
            "multi_llm": {"status": "Configuration required", "ready": False, "reason": "Public free lane not configured."},
        }
    vcols = st.columns(2)
    with vcols[0]:
        components.version_card(
            VERSION_LABELS["single_llm"],
            VERSION_SUBTITLES["single_llm"],
            *VERSION_STATS["single_llm"],
            readiness_report["single_llm"]["status"],
            readiness_report["single_llm"]["reason"],
            key="dossier_configure_v1",
            on_configure=lambda: _configure_version("single_llm"),
        )
    with vcols[1]:
        components.version_card(
            VERSION_LABELS["multi_llm"],
            VERSION_SUBTITLES["multi_llm"],
            *VERSION_STATS["multi_llm"],
            readiness_report["multi_llm"]["status"],
            readiness_report["multi_llm"]["reason"],
            key="dossier_configure_v2",
            on_configure=lambda: _configure_version("multi_llm"),
        )
    st.caption(
        "The controlled comparison holds everything identical between versions except the "
        "participant model assignment. Select a version below to open the Live Courtroom "
        "with that version pre-selected."
    )

    st.subheader("Begin")
    st.caption(
        "Opening this dossier makes no model calls. The synthetic demonstration is offline "
        "and prewritten; live execution requires explicit confirmation."
    )
    st.subheader("Submit charge sheet")
    st.caption("Use the official case sheet or upload the same agreed-format JSON template. "
               "Submission is validated before academic execution; no provider call occurs.")
    method = st.radio("Charge-sheet input", ["Use official Jon Snow charge sheet", "Upload JSON"],
                      key="charge_sheet_method", on_change=_charge_sheet_method_changed)
    if method.startswith("Use"):
        st.download_button("Download official JSON template",
                           json.dumps(official_charge_sheet(), indent=2),
                           "TRB-JS-001-charge-sheet.json", "application/json",
                           key="download_charge_sheet_template")
        if st.button("Submit official charge sheet", key="submit_official_charge_sheet"):
            _submit_charge_sheet(official_charge_sheet(), "official")
    else:
        uploaded = st.file_uploader("Upload agreed-format JSON charge sheet",
                                    type=["json"], key=f"charge_sheet_upload_{st.session_state.get('_charge_sheet_upload_widget_version', 0)}")
        if uploaded is None and st.session_state.get("_charge_sheet_upload_fingerprint") is not None:
            _invalidate_charge_sheet()
        if uploaded is not None:
            uploaded_bytes = uploaded.getvalue()
            fingerprint = hashlib.sha256(uploaded_bytes).hexdigest()
            if fingerprint != st.session_state.get("_charge_sheet_upload_fingerprint"):
                if st.session_state.get("_charge_sheet_upload_fingerprint") is not None:
                    _invalidate_charge_sheet()
                st.session_state["_charge_sheet_upload_fingerprint"] = fingerprint
            if uploaded.size > MAX_UPLOAD_BYTES:
                _invalidate_charge_sheet()
                st.error("Charge sheet exceeds the 256 KB upload limit.")
            else:
                try:
                    parsed = parse_json_no_duplicates(uploaded_bytes.decode("utf-8"))
                    st.json(parsed)
                    if st.button("Validate and submit charge sheet", key="submit_uploaded_charge_sheet"):
                        _submit_charge_sheet(parsed, "uploaded_json")
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    _invalidate_charge_sheet()
                    st.error(f"Invalid charge-sheet JSON: {exc}")
    if st.button("Reset to official charge sheet", key="reset_charge_sheet"):
        _invalidate_charge_sheet()
        st.session_state["_charge_sheet_reset_pending"] = True
        st.rerun()
    errors = st.session_state.get("_charge_sheet_errors") or []
    for error in errors:
        st.error(error)
    submission = st.session_state.get("charge_sheet_submission")
    if submission:
        st.success(f"Charge sheet submitted · {submission['submission_id']} · "
                   f"SHA-256 {submission['charge_sheet_sha256'][:16]}…")
        st.caption("Validated official case content is ready for Live Courtroom.")
    st.caption(
        "Actions: Run offline synthetic demonstration · Explore evidence · Configure live Tribunal"
    )
    cols = st.columns(3)
    with cols[0]:
        st.button(
            "Run offline synthetic demonstration",
            key="dossier_run_mock",
            type="primary",
            on_click=_run_demo,
            width="stretch",
        )
    with cols[1]:
        st.button(
            "Explore evidence",
            key="dossier_explore_evidence",
            on_click=_explore_evidence,
            width="stretch",
        )
    with cols[2]:
        st.button(
            "Configure live Tribunal",
            key="dossier_configure_live",
            on_click=_configure_live,
            width="stretch",
        )

    st.markdown(f"**What happened:** {esc(WHAT_HAPPENED)}")
    st.markdown(f"**Moral and political scope:** {esc(TYPE_OF_JUDGMENT)}")

    components.rule()
    st.subheader("Official evidence restrictions")
    st.caption(f"Charge-sheet source: {SOURCE}")
    for rule in EVIDENCE_RULES:
        st.markdown(f"- {esc(rule)}")
    st.markdown(
        f"**Not allowed unless the exercise leader clearly authorises them:** "
        f"{esc(NOT_ALLOWED_EVIDENCE)}"
    )
    st.caption(f"Note to judges: {JUDGE_NOTE}")

    components.rule()
    st.header("Agreed factual record")
    st.caption(
        "F1–F8 are the agreed record. Each card expands to its original fact text. "
        "Historical and later events are not used as justification."
    )
    for fid, fact in FACTS.items():
        title = FACT_TITLES.get(fid, "Agreed fact")
        with st.expander(f"{fid} — {title}", expanded=False):
            st.markdown(f"**{esc(fid)} — {esc(title)}**")
            st.markdown(esc(fact))
            st.caption(f"Source: {SOURCE}")
            st.caption(
                "Deterministic citation checks confirm this ID exists; semantic support "
                "remains unverified."
            )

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
            components.meta_card(
                profile["name"],
                f"{profile['tagline']} · {profile['side']} · speaks for {profile['speaks_for']}",
            )
    st.markdown("#### Prosecution advocates")
    prosecution = ["daenerys", "grey_worm"]
    cols = st.columns(2)
    for i, key in enumerate(prosecution):
        profile = ADVOCATES[key]
        with cols[i]:
            components.meta_card(
                profile["name"],
                f"{profile['tagline']} · {profile['side']} · speaks for {profile['speaks_for']}",
            )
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
        with st.expander(
            f"{profile['name']} · {profile['title']} ({profile['based_on']})", expanded=False
        ):
            st.markdown(f"**Focus:** {esc(profile['main_focus'])}")
            st.markdown(f"**What matters most:** {esc(profile['what_matters_most'])}")
            for book in profile.get("books", []):
                if isinstance(book, (list, tuple)) and len(book) >= 2:
                    st.markdown(f"- *{esc(book[0])}* — {esc(book[1])}")
            st.caption(f"Limits: {profile.get('limits', '')}")
    st.subheader("Complete page-16 bibliography")
    st.markdown(f"- {BIBLIOGRAPHY['course']}")
    st.markdown(f"- {BIBLIOGRAPHY['series']}")
    for author, title, year in BIBLIOGRAPHY["books"]:
        st.markdown(f"- {author}, *{title}* ({year})")
    st.markdown("**Free online reading**")
    for link in BIBLIOGRAPHY["reading_links"]:
        st.markdown(f"- {link}")
    st.caption(BIBLIOGRAPHY["disclaimer"])
    st.caption(BIBLIOGRAPHY["spelling_note"])
