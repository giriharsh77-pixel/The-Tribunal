"""Web entry point for the Tribunal case."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from tribunal import llm
from tribunal.audit import build_audit_bundle
from tribunal.facts import CASE_ID, QUESTION
from tribunal.llm import LLMError
from tribunal.pipeline import PipelineError, run_case
from tribunal.report import render_case_report


def execute(provider):
    state = st.session_state
    state.pop("result", None)
    state.pop("failed_records", None)
    state.pop("audit_bundle", None)
    state.pop("error", None)
    with TemporaryDirectory() as directory:
        root = Path(directory)
        try:
            client = llm.make_client(provider)
            state.result = run_case(client, client, root, seed=0)
            state.result_mode = provider
            state.live_failed = False
            try:
                state.audit_bundle = build_audit_bundle(root)
            except Exception:
                state.audit_bundle = None
        except (LLMError, PipelineError) as exc:
            state.live_failed = provider == "openai" or state.get("live_failed", False)
            if isinstance(exc, PipelineError):
                state.error = str(exc)
            else:
                state.error = "The model request failed. Check the configured endpoint, model, credentials and provider availability."
            records = {str(p.relative_to(root)): json.loads(p.read_bytes())
                       for p in sorted(root.rglob("*.json"))}
            if records:
                state.failed_records = json.dumps(records, indent=2)
            if (root / "manifest.json").exists():
                try:
                    state.audit_bundle = build_audit_bundle(root)
                except Exception:
                    state.audit_bundle = None


st.set_page_config(page_title="Tribunal · Jon Snow")
st.title("The Tribunal")
st.caption(f"Case {CASE_ID} · Jon Snow")
st.write(QUESTION)
st.caption("A live case uses 14 model calls before retries.")
live = st.button("Run live tribunal", type="primary")
fallback = False
if st.session_state.get("live_failed"):
    fallback = st.button("Use mock fallback")
if live or fallback:
    with st.spinner("Preparing arguments and reviewing rulings…"):
        execute("openai" if live else "mock")
    st.rerun()

if st.session_state.get("error"):
    st.error(st.session_state.error)
    if st.session_state.get("failed_records"):
        st.download_button("Download failed attempts", st.session_state.failed_records,
                           "failed-attempts.json", "application/json")

if "result" in st.session_state:
    result = st.session_state.result
    mode = st.session_state.result_mode
    if mode == "mock":
        st.warning("Mock fallback · These are simulated arguments and rulings.")
    report = render_case_report(result)
    st.download_button("Download report", report, f"{CASE_ID}-{mode}.md", "text/markdown")
    st.download_button("Download audit trail", json.dumps(result, ensure_ascii=False, indent=2),
                       f"{CASE_ID}-{mode}.json", "application/json")
    if st.session_state.get("audit_bundle"):
        st.download_button("Download audit bundle (ZIP)", st.session_state.audit_bundle,
                           f"{CASE_ID}-{mode}-audit.zip", "application/zip")
    st.markdown(report)
