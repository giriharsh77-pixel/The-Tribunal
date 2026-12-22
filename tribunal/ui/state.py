"""Session-safe state and explicit execution lifecycle for the UI."""
from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional

import streamlit as st

from .. import llm
from ..audit import build_audit_bundle, collect_bundle_files
from ..audit_analysis import ISO_LIMITATIONS
from ..llm import LLMError, sanitize_error_text, sanitize_visible_text
from ..pipeline import PipelineError, run_case
from ..provenance import utc_timestamp
from ..safeguards import (
    ExecutionLimits,
    MIN_STANDARD_MODEL_CALLS,
    assert_live_confirmation,
)

NAV_PAGES = [
    "Case Dossier",
    "Live Courtroom",
    "Arguments",
    "Judicial Chamber",
    "Research Lab",
    "Audit Inspector",
]

PROVIDER_MOCK = "Offline mock demonstration"
PROVIDER_LIVE = "Live provider"

_DEFAULTS = {
    "nav": "Case Dossier",
    "provider_choice": PROVIDER_MOCK,
    "live_confirmed": False,
    "confirm_live": False,
    "trial_status": "idle",
    "result": None,
    "result_mode": None,
    "trial_id": None,
    "audit_artifacts": {},
    "audit_bundle": None,
    "events": [],
    "error": None,
    "error_category": None,
    "selected_fact": None,
    "research_demo": None,
    "selected_judge": None,
    "trial_started_at": None,
    "trial_finished_at": None,
}


def init_state() -> None:
    """Initialise session state only; never create a client or call a model."""
    for key, value in _DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = copy.deepcopy(value)


def mode_label(mode: Optional[str]) -> str:
    if mode == "mock":
        return "Offline mock demonstration"
    if mode == "openai":
        return "Live provider"
    if isinstance(mode, str) and mode:
        return mode
    return "Not run yet"


def current_limits() -> tuple[Optional[ExecutionLimits], Optional[str]]:
    try:
        return ExecutionLimits.from_env(), None
    except ValueError as exc:
        return None, str(exc)


def _capture_audit(root: Path) -> tuple[dict, Optional[bytes]]:
    artifacts: dict[str, bytes] = {}
    root = Path(root)
    for rel in collect_bundle_files(root):
        try:
            path = root / rel
            if path.is_file() and not path.is_symlink():
                resolved = path.resolve()
                resolved.relative_to(root.resolve())
                artifacts[rel] = path.read_bytes()
        except (OSError, ValueError):
            continue
    bundle = None
    try:
        if artifacts:
            bundle = build_audit_bundle(root)
    except Exception:
        bundle = None
    return artifacts, bundle


def _safe_category(exc: BaseException, artifacts: dict) -> str:
    category = getattr(exc, "category", None)
    if isinstance(category, str) and category:
        return sanitize_visible_text(category)
    manifest = artifacts.get("manifest.json")
    if manifest:
        try:
            parsed = json.loads(manifest.decode("utf-8", "ignore"))
            if isinstance(parsed, dict) and isinstance(parsed.get("error_category"), str):
                return sanitize_visible_text(parsed["error_category"])
        except (ValueError, UnicodeDecodeError):
            pass
    if isinstance(exc, PipelineError):
        return "pipeline_error"
    if isinstance(exc, LLMError):
        return "provider_error"
    return "runtime_error"


def request_navigation(page: str) -> None:
    """Queue a navigation change for the next rerun before widgets are created."""
    if page in NAV_PAGES:
        st.session_state["_pending_nav"] = page


def navigate(page: str) -> None:
    request_navigation(page)
    st.rerun()


def apply_pending_navigation() -> None:
    pending = st.session_state.pop("_pending_nav", None)
    if pending in NAV_PAGES:
        st.session_state["nav"] = pending


def reset_trial() -> None:
    """Explicit new-trial action: clear trial state without making any model call."""
    for key in (
        "result", "result_mode", "trial_id", "audit_artifacts", "audit_bundle",
        "events", "error", "error_category", "selected_fact", "selected_judge",
        "trial_started_at", "trial_finished_at",
    ):
        st.session_state[key] = copy.deepcopy(_DEFAULTS[key])
    st.session_state.trial_status = "idle"
    st.session_state.live_confirmed = False
    st.session_state.confirm_live = False


def execute_trial(provider: str, *, confirmed: bool = False) -> bool:
    """Run one trial in a temporary run scope with sanitized success/failure capture.

    Successful artifacts and partial sanitized failure evidence are captured while
    the temporary directory is still available; no widget state is mutated inline
    except non-widget state keys.
    """
    if provider == "openai":
        assert_live_confirmation(confirmed is True and st.session_state.get("live_confirmed") is True)
    elif provider != "mock":
        raise ValueError("Provider must be 'mock' or 'openai'.")

    state = st.session_state
    if state.get("_trial_in_progress"):
        return False
    limits, limit_error = current_limits()
    if limits is None:
        state.error = f"Invalid server-side execution limits: {limit_error}"
        state.error_category = "invalid_execution_limits"
        state.trial_status = "failed"
        state.result = None
        return False

    state["_trial_in_progress"] = True
    previous = {
        "result": state.get("result"),
        "result_mode": state.get("result_mode"),
        "trial_status": state.get("trial_status"),
        "trial_id": state.get("trial_id"),
        "audit_artifacts": state.get("audit_artifacts"),
        "audit_bundle": state.get("audit_bundle"),
        "error": state.get("error"),
        "error_category": state.get("error_category"),
        "selected_fact": state.get("selected_fact"),
    }
    state.result = None
    state.result_mode = provider
    state.trial_status = "running"
    state.trial_id = None
    state.audit_artifacts = {}
    state.audit_bundle = None
    state.events = []
    state.error = None
    state.error_category = None
    state.selected_fact = None
    state.trial_started_at = utc_timestamp()
    state.trial_finished_at = None

    events = []
    lock = threading.Lock()

    def on_event(payload):
        with lock:
            events.append(dict(payload) if isinstance(payload, dict) else {"event": "event", "payload": payload})

    succeeded = False
    try:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            client = llm.make_client(provider)
            try:
                result = run_case(
                    client, client, root, seed=0,
                    on_event=on_event, limits=limits,
                )
                artifacts, bundle = _capture_audit(root)
                state.result = result
                state.result_mode = provider
                state.trial_status = "completed"
                state.trial_id = result.get("trial_id")
                state.audit_artifacts = artifacts
                state.audit_bundle = bundle
                state.error = None
                state.error_category = None
                succeeded = True
            except Exception as exc:
                artifacts, bundle = _capture_audit(root)
                state.result = None
                state.result_mode = provider
                state.trial_status = "failed"
                state.trial_id = None
                state.error = sanitize_error_text(
                    str(exc) or type(exc).__name__, limit=500
                ) or type(exc).__name__
                state.error_category = _safe_category(exc, artifacts)
                state.audit_artifacts = artifacts
                state.audit_bundle = bundle
    except Exception as exc:
        # Failure before the run scope could start (for example client configuration).
        state.result = None
        state.result_mode = provider
        state.trial_status = "failed"
        state.trial_id = None
        state.error = sanitize_error_text(str(exc) or type(exc).__name__, limit=500)
        state.error_category = _safe_category(exc, {})
        state.audit_artifacts = {}
        state.audit_bundle = None
    finally:
        with lock:
            captured_events = list(events)
        state.events = captured_events
        state.trial_finished_at = utc_timestamp()
        state["_trial_in_progress"] = False
    return succeeded


def parse_session_json(name: str):
    raw = st.session_state.get("audit_artifacts", {}).get(name)
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8", "ignore"))
    except (ValueError, UnicodeDecodeError):
        return None


def session_call_log() -> list[dict]:
    raw = st.session_state.get("audit_artifacts", {}).get("call_log.jsonl")
    if not raw:
        return []
    records = []
    for line in raw.decode("utf-8", "ignore").splitlines():
        if not line.strip():
            continue
        try:
            parsed = json.loads(line)
        except ValueError:
            continue
        if isinstance(parsed, dict):
            records.append(parsed)
    return records


def session_role_records() -> tuple[dict, dict]:
    """Return advocate/judge records from result or captured role artifacts."""
    state = st.session_state
    result = state.get("result")
    advocates: dict = {}
    judges: dict = {}
    if isinstance(result, dict):
        if isinstance(result.get("advocates"), dict):
            advocates = result["advocates"]
        if isinstance(result.get("judges"), dict):
            judges = result["judges"]
    artifacts = state.get("audit_artifacts", {})
    for group, target in (("advocates", advocates), ("judges", judges)):
        if target:
            continue
        for rel, raw in sorted(artifacts.items()):
            if not rel.startswith(group + "/") or not rel.endswith(".json"):
                continue
            try:
                record = json.loads(raw.decode("utf-8", "ignore"))
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(record, dict):
                target[Path(rel).stem] = record
    return advocates, judges


__all__ = [
    "NAV_PAGES",
    "PROVIDER_MOCK",
    "PROVIDER_LIVE",
    "init_state",
    "request_navigation",
    "navigate",
    "apply_pending_navigation",
    "reset_trial",
    "execute_trial",
    "mode_label",
    "current_limits",
    "parse_session_json",
    "session_call_log",
    "session_role_records",
    "ISO_LIMITATIONS",
    "MIN_STANDARD_MODEL_CALLS",
]
