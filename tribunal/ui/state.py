"""Session-safe state and explicit execution lifecycle for the UI."""
from __future__ import annotations

import copy
import json
import os
import threading
from contextlib import nullcontext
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
    assert_live_execution_allowed,
    get_concurrency_limiter,
    get_live_rate_limiter,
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


def server_secrets() -> dict:
    """Read server-side Streamlit Secrets as a plain dict without exposing values.

    Never reads `.env` or client-provided state. Any absence or malformed secret
    store degrades to an empty mapping so public demo mode remains usable.
    """
    try:
        raw = st.secrets
        if isinstance(raw, dict):
            return dict(raw)
        if hasattr(raw, "to_dict"):
            value = raw.to_dict()
            return dict(value) if isinstance(value, dict) else {}
        return dict(raw)
    except Exception:
        return {}


def mode_label(mode: Optional[str]) -> str:
    if mode == "mock":
        return "Offline mock demonstration"
    if mode in ("openai", "gemini", "openrouter"):
        return f"Live provider ({mode})"
    if isinstance(mode, str) and mode:
        return mode
    return "Not run yet"


def is_live_mode(mode: Optional[str]) -> bool:
    return mode in ("openai", "gemini", "openrouter", "live") or bool(
        isinstance(mode, str) and mode.startswith("live")
    )


def current_limits(secrets: Optional[dict] = None) -> tuple[Optional[ExecutionLimits], Optional[str]]:
    try:
        resolved_secrets = server_secrets() if secrets is None else secrets
        return ExecutionLimits.from_env(secrets=resolved_secrets), None
    except ValueError as exc:
        return None, str(exc)


def live_config_disclosure(secrets: Optional[dict] = None) -> dict:
    """Non-secret summary of the server-selected live provider/model for disclosure."""
    resolved_secrets = server_secrets() if secrets is None else secrets
    try:
        provider = llm.resolve_provider_name(None, secrets=resolved_secrets)
        if provider == "mock":
            return {"provider": "mock", "model": "unavailable", "configured": False,
                    "note": "TRIBUNAL_PROVIDER is set to mock; no live provider is selected."}
        spec = llm.PROVIDER_REGISTRY.get(provider, {})
        cfg = llm.LLMConfig.from_env(provider=provider, secrets=resolved_secrets)
        configured = bool(cfg.model) and bool(
            cfg.base_url and (cfg.api_key or not spec.get("key_required"))
        )
        return {
            "provider": provider,
            "label": spec.get("label", provider),
            "model": cfg.model or "not configured",
            "configured": configured,
            "live_enabled": str(
                (os.environ.get("TRIBUNAL_LIVE_ENABLED")
                 or resolved_secrets.get("TRIBUNAL_LIVE_ENABLED") or "")
            ).strip().lower() in ("1", "true", "yes", "on"),
        }
    except Exception as exc:
        return {
            "provider": "unavailable",
            "model": "unavailable",
            "configured": False,
            "note": sanitize_error_text(str(exc), limit=240) or type(exc).__name__,
        }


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


def _record_pre_run_failure(state, provider_mode: str, exc: BaseException) -> None:
    state.result = None
    state.result_mode = provider_mode
    state.trial_status = "failed"
    state.trial_id = None
    state.audit_artifacts = {}
    state.audit_bundle = None
    state.events = []
    state.selected_fact = None
    state.selected_judge = None
    state.trial_started_at = utc_timestamp()
    state.trial_finished_at = utc_timestamp()
    state.error = sanitize_error_text(str(exc) or type(exc).__name__, limit=500)
    state.error_category = _safe_category(exc, {})


def execute_trial(provider: str, *, confirmed: bool = False) -> bool:
    """Run one trial in a temporary run scope with sanitized success/failure capture.

    Live execution is re-authorized at execution time, requires explicit
    confirmation and applies process-local rate/concurrency limits plus per-trial
    call/retry/timeout bounds. No provider client is created when a gate fails.
    Successful artifacts and partial sanitized failure evidence are captured while
    the temporary directory is still available.
    """
    state = st.session_state
    if state.get("_trial_in_progress"):
        return False

    if provider == "mock":
        is_live = False
        resolved_provider = "mock"
        secrets: dict = {}
    elif provider in ("openai", "live", "gemini", "openrouter"):
        is_live = True
        secrets = server_secrets()
        explicit_provider = provider if provider in ("gemini", "openrouter") else None
        try:
            resolved_provider = llm.resolve_provider_name(
                explicit_provider, secrets=secrets
            )
            if resolved_provider == "mock":
                raise LLMError(
                    "TRIBUNAL_PROVIDER is set to mock; choose a configured live provider.",
                    category="configuration_error", retryable=False,
                )
            operator = llm.config_lookup("TRIBUNAL_OPERATOR_ID", secrets=secrets)
            assert_live_execution_allowed(operator, secrets=secrets)
            assert_live_confirmation(
                confirmed is True and state.get("live_confirmed") is True
            )
        except Exception as exc:
            _record_pre_run_failure(
                state, resolved_provider if "resolved_provider" in locals() else provider, exc
            )
            return False
    else:
        raise ValueError(
            "Provider must be mock, gemini, openrouter or openai (generic live)."
        )

    limits, limit_error = current_limits(secrets)
    if limits is None:
        err = LLMError(
            f"Invalid server-side execution limits: {limit_error}",
            category="invalid_execution_limits", retryable=False,
        )
        _record_pre_run_failure(state, resolved_provider, err)
        return False

    limiter = rate_limiter = None
    live_scope = None
    if is_live:
        try:
            rate_limiter = get_live_rate_limiter(limits.rate_limit_per_minute)
            rate_key = llm.config_lookup("TRIBUNAL_OPERATOR_ID", secrets=secrets) or "live"
            rate_limiter.check(rate_key)
            limiter = get_concurrency_limiter(limits.max_concurrent_trials)
            live_scope = limiter.acquire(rate_key)
            live_scope.__enter__()
        except Exception as exc:
            if live_scope is not None:
                try:
                    live_scope.__exit__(None, None, None)
                except Exception:
                    pass
            _record_pre_run_failure(state, resolved_provider, exc)
            return False

    state["_trial_in_progress"] = True
    state.result = None
    state.result_mode = resolved_provider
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
            if is_live:
                client = llm.make_client(
                    resolved_provider,
                    secrets=secrets,
                    timeout=limits.request_timeout_seconds,
                )
            else:
                client = llm.make_client("mock")
            try:
                result = run_case(
                    client, client, root, seed=0,
                    on_event=on_event, limits=limits, max_retries=limits.max_retries,
                )
                artifacts, bundle = _capture_audit(root)
                state.result = result
                state.result_mode = resolved_provider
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
                state.result_mode = resolved_provider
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
        state.result_mode = resolved_provider
        state.trial_status = "failed"
        state.trial_id = None
        state.error = sanitize_error_text(str(exc) or type(exc).__name__, limit=500)
        state.error_category = _safe_category(exc, {})
        state.audit_artifacts = {}
        state.audit_bundle = None
    finally:
        if live_scope is not None:
            try:
                live_scope.__exit__(None, None, None)
            except Exception:
                pass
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
    "is_live_mode",
    "server_secrets",
    "live_config_disclosure",
    "current_limits",
    "parse_session_json",
    "session_call_log",
    "session_role_records",
    "ISO_LIMITATIONS",
    "MIN_STANDARD_MODEL_CALLS",
]
