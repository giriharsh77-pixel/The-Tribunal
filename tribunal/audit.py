"""Runtime auditability for Tribunal case executions (Turn 03).

Persists an execution-scoped sanitized audit bundle: incremental invocation-boundary
context capture, append-only model call lifecycle log, deterministic context-isolation
inspection, evidence traceability, metrics, manifest integrity checks and safe archive
export. Hashing proves artifact integrity only, never semantic truth or deterministic
live generation.
"""
from __future__ import annotations

import json
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__ as APP_VERSION
from . import prompts
from .audit_analysis import (
    build_evidence_trace,
    compute_metrics,
    inspect_context_isolation,
)
from .audit_bundle import (
    artifact_checksums,
    build_audit_bundle,
    canonical_json,
    collect_bundle_files,
    export_audit_bundle,
    sha256_file,
    sha256_json,
    sha256_text,
    verify_manifest,
    write_manifest,
)
from .facts import CASE_ID, render_charge_sheet
from .llm import sanitize_value, sanitize_visible_text
from .profiles import ADVOCATES, JUDGES
from .safeguards import CallBudget, ExecutionLimits
from .provenance import (
    SCHEMA_VERSION,
    client_snapshot,
    execution_mode,
    judge_prompt_hashes,
    utc_timestamp,
)

AUDIT_SCHEMA_VERSION = SCHEMA_VERSION
MANIFEST_FILENAME = "manifest.json"
CONTEXT_FILENAME = "context.json"
CALL_LOG_FILENAME = "call_log.jsonl"
METRICS_FILENAME = "metrics.json"
ISOLATION_FILENAME = "isolation_report.json"
EVIDENCE_FILENAME = "evidence_trace.json"

TOP_LEVEL_AUDIT_FILES = (
    CONTEXT_FILENAME,
    CALL_LOG_FILENAME,
    METRICS_FILENAME,
    ISOLATION_FILENAME,
    EVIDENCE_FILENAME,
    MANIFEST_FILENAME,
)

REDACTION_INFO = {
    "enabled": True,
    "mode": "deterministic_secret_redaction",
    "patterns": [
        "sk-* secret-like tokens",
        "Bearer tokens",
        "credential assignments (authorization/api_key/token/secret/password)",
    ],
    "hidden_reasoning": "provider reasoning/CoT fields are never requested for persistence or stored",
    "limitations": (
        "Deterministic redaction catches known credential-like patterns only. It does not "
        "guarantee detection of arbitrary private text or establish semantic truth. Only "
        "sanitized model-visible inputs, public outputs and provider usage metadata are stored."
    ),
}


def generate_trial_id() -> str:
    return "trial-" + uuid.uuid4().hex


def generate_call_id() -> str:
    return "call-" + uuid.uuid4().hex


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sanitize_value(data), indent=2, ensure_ascii=False), encoding="utf-8")


def effective_generation_settings(client: Any, temperature: Optional[float]) -> dict:
    cfg = getattr(client, "cfg", None)
    if cfg is not None and hasattr(cfg, "temperature"):
        effective_temp = getattr(cfg, "temperature", None) if temperature is None else temperature
        return {
            "temperature": effective_temp,
            "max_tokens": getattr(cfg, "max_tokens", None),
            "reasoning_effort": getattr(cfg, "reasoning_effort", "") or None,
        }
    return {
        "temperature": temperature if temperature is not None else getattr(client, "temperature", None),
        "max_tokens": getattr(client, "max_tokens", None),
        "reasoning_effort": getattr(client, "reasoning_effort", None) or None,
    }


def provider_name(client: Any) -> str:
    explicit = getattr(client, "provider", None)
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    return "mock" if execution_mode(client) == "mock" else "openai_compatible"


class CallObserver:
    """In-memory observer attached to one logical model call; never persists raw payloads."""

    def __init__(self):
        self.request_payload: Optional[dict] = None
        self.request_sha256: Optional[str] = None
        self.usage: Optional[dict] = None

    def on_request(self, payload: dict) -> None:
        sanitized = sanitize_value(payload)
        self.request_payload = sanitized
        self.request_sha256 = sha256_json(sanitized)

    def on_response(self, content: str, usage: Optional[dict]) -> None:
        # Public response content is held only for usage/verification; hidden reasoning
        # fields are never passed by the provider client.
        self.usage = sanitize_value(usage) if isinstance(usage, dict) else None


def verify_provider_request(observer: Optional[CallObserver], client: Any,
                            system_message: str, user_message: str) -> tuple:
    if observer is None or not observer.request_payload or not observer.request_sha256:
        return None, "unavailable"
    payload = observer.request_payload
    # Role-based routing requests the participant's assigned model, which differs
    # from the routed client's summary model; prefer the observer's expectation.
    expected_model = getattr(observer, "expected_model", None) or getattr(
        client, "model", None
    )
    matched = payload.get("model") == expected_model
    messages = payload.get("messages")
    if isinstance(messages, list) and len(messages) >= 2:
        try:
            matched = matched and messages[0].get("role") == "system" and \
                messages[0].get("content") == system_message and \
                messages[1].get("role") == "user" and messages[1].get("content") == user_message
        except AttributeError:
            matched = False
    elif "instructions" in payload or "input" in payload:
        matched = matched and payload.get("instructions") == system_message and \
            payload.get("input") == user_message
    else:
        matched = False
    return observer.request_sha256, ("matched" if matched else "mismatch")


def _profile_hashes() -> dict:
    return {
        "advocates": {k: sha256_json(ADVOCATES[k]) for k in sorted(ADVOCATES)},
        "judges": {k: sha256_json(JUDGES[k]) for k in sorted(JUDGES)},
    }


def _default_prompt_hashes() -> dict:
    return {
        "advocates": {k: sha256_text(prompts.advocate_system(k, ADVOCATES[k]))
                      for k in sorted(ADVOCATES)},
        "judges": judge_prompt_hashes(),
    }


def _git_state() -> dict:
    root = Path(__file__).resolve().parents[1]
    try:
        commit = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=3, check=False,
        )
        if commit.returncode != 0:
            return {"available": False, "commit": None, "branch": None, "working_tree": "unknown"}
        branch = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=3, check=False,
        )
        status = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True, text=True, timeout=3, check=False,
        )
        dirty = bool(status.stdout.strip()) if status.returncode == 0 else True
        return {
            "available": True,
            "commit": commit.stdout.strip() or None,
            "branch": branch.stdout.strip() if branch.returncode == 0 else None,
            "working_tree": "dirty" if dirty else "clean",
        }
    except Exception:
        return {"available": False, "commit": None, "branch": None, "working_tree": "unknown"}


class TrialAudit:
    """Execution-scoped audit writer. Thread-safe for parallel advocate/judge calls."""

    def __init__(self, out_dir: Path, *, trial_id: Optional[str] = None,
                 on_event=None, adv_client=None, judge_client=None,
                 seed: Optional[int] = None, pricing: Optional[dict] = None,
                 limits: Optional[ExecutionLimits] = None, submission: Optional[dict] = None,
                 review_policy: str = "enhanced_semantic_review"):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.trial_id = trial_id or generate_trial_id()
        self.on_event = on_event
        self.seed = seed
        self.pricing = pricing
        self.limits = limits or ExecutionLimits()
        self.submission = sanitize_value(submission) if isinstance(submission, dict) else None
        if review_policy not in ("standard_academic", "enhanced_semantic_review"):
            raise ValueError("Unknown review policy.")
        self.review_policy = review_policy
        self.call_budget = CallBudget(self.limits.max_model_calls)
        self.adv_client = adv_client
        self.judge_client = judge_client
        self.advocate_order: Optional[List[str]] = None
        self.lock = threading.RLock()
        self._start_monotonic = time.monotonic()
        self._created_at = utc_timestamp()
        self._calls: List[dict] = []
        self._call_records: List[dict] = []
        self._adv_snapshot = client_snapshot(adv_client) if adv_client is not None else {}
        self._judge_snapshot = client_snapshot(judge_client) if judge_client is not None else {}
        # Persist empty audit files immediately so partial failures always leave evidence.
        self._write_context()
        (self.out_dir / CALL_LOG_FILENAME).touch(exist_ok=True)

    # -- core incremental capture ------------------------------------------------
    def new_call_id(self) -> str:
        return generate_call_id()

    def reserve_model_call(self) -> int:
        return self.call_budget.reserve()

    def last_error_category(self) -> Optional[str]:
        records = self._call_records_from_disk()
        for record in reversed(records):
            if isinstance(record, dict) and record.get("error_category"):
                return str(record["error_category"])
        return None

    def new_observer(self) -> CallObserver:
        return CallObserver()

    def _context_document(self) -> dict:
        return {
            "schema_version": AUDIT_SCHEMA_VERSION,
            "trial_id": self.trial_id,
            "created_at": self._created_at,
            "updated_at": utc_timestamp(),
            "redaction": REDACTION_INFO,
            "calls": self._calls,
            "charge_sheet_submission": self.submission,
            "review_policy": self.review_policy,
            "semantic_review_status": "not_performed" if self.review_policy == "standard_academic" else "performed",
        }

    def _write_context(self) -> None:
        with self.lock:
            _write_json(self.out_dir / CONTEXT_FILENAME, self._context_document())

    def record_context(self, *, call_id: str, agent: Optional[str], stage: str,
                       attempt: int, timestamp: str, system_message: str, user_message: str,
                       additional_visible_context: Optional[dict] = None,
                       prompt_variant: Optional[str] = None,
                       parent_call_id: Optional[str] = None,
                       client: Any = None, temperature: Optional[float] = None,
                       observer: Optional[CallObserver] = None) -> dict:
        system_sanitized = sanitize_visible_text(system_message)
        user_sanitized = sanitize_visible_text(user_message)
        extra = sanitize_value(additional_visible_context or {})
        request_sha, verification = verify_provider_request(
            observer, client, system_sanitized, user_sanitized
        )
        expected_model = getattr(observer, "expected_model", None) if observer else None
        requested_model = str(expected_model) if expected_model else getattr(
            client, "model", "?"
        )
        entry = {
            "trial_id": self.trial_id,
            "call_id": call_id,
            "agent": agent,
            "stage": stage,
            "attempt": attempt,
            "parent_call_id": parent_call_id,
            "timestamp": timestamp,
            "system_message": system_sanitized,
            "user_message": user_sanitized,
            "additional_visible_context": extra,
            "system_sha256": sha256_text(system_sanitized),
            "user_sha256": sha256_text(user_sanitized),
            "prompt_hash": sha256_text(canonical_json(
                {"system": system_sanitized, "user": user_sanitized}
            )),
            "input_hash": sha256_text(canonical_json(
                {"system": system_sanitized, "user": user_sanitized}
            )),
            "prompt_version": prompts.PROMPT_VERSION,
            "prompt_variant": prompt_variant or (
                "pack_review" if stage == "pack_review" else stage
            ),
            "model": requested_model,
            "requested_model": requested_model,
            "responding_model": getattr(observer, "responding_model", None) if observer else None,
            "model_identity": getattr(observer, "model_identity", None) if observer else None,
            "provider": provider_name(client),
            "execution_mode": execution_mode(client),
            "generation_settings": effective_generation_settings(client, temperature),
            "provider_request_sha256": request_sha,
            "provider_request_verification": verification,
        }
        entry = sanitize_value(entry)
        with self.lock:
            self._calls.append(entry)
            self._write_context()
        return entry

    def append_call_log(self, record: dict) -> None:
        clean = sanitize_value(record)
        line = json.dumps(clean, ensure_ascii=False)
        with self.lock:
            self._call_records.append(clean)
            with (self.out_dir / CALL_LOG_FILENAME).open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
                fh.flush()

    def emit_event(self, event: str, **fields) -> Optional[dict]:
        payload = {
            "event": event,
            "trial_id": self.trial_id,
            "timestamp": utc_timestamp(),
        }
        payload.update(fields)
        payload = sanitize_value(payload)
        callback = self.on_event
        if callback is not None:
            callback(payload)
        return payload

    # -- finalization --------------------------------------------------------------
    def _load_partial_results(self) -> dict:
        partial = {
            "schema_version": SCHEMA_VERSION,
            "case_id": CASE_ID,
            "trial_id": self.trial_id,
            "run_id": self.out_dir.name,
            "reviewed": False,
            "advocates": {},
            "judges": {},
            "advocate_order_shown_to_judges": self.advocate_order or list(ADVOCATES),
        }
        for group in ("advocates", "judges"):
            directory = self.out_dir / group
            if not directory.is_dir():
                continue
            for path in sorted(directory.glob("*.json")):
                try:
                    partial[group][path.stem] = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
        return partial

    def _call_records_from_disk(self) -> List[dict]:
        if self._call_records:
            return list(self._call_records)
        path = self.out_dir / CALL_LOG_FILENAME
        if not path.is_file():
            return []
        out = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return out

    def _combined_execution_mode(self, results: Optional[dict]) -> str:
        if isinstance(results, dict) and results.get("execution_mode"):
            return results["execution_mode"]
        clients = [c for c in (self.adv_client, self.judge_client) if c is not None]
        resolved = [execution_mode(c) for c in clients]
        if not resolved:
            return "unknown"
        return resolved[0] if len(set(resolved)) == 1 else "+".join(dict.fromkeys(resolved))

    def _identity_report(self) -> Optional[dict]:
        """Routed identity report when the client records one; empty otherwise."""
        for client in (self.adv_client, self.judge_client):
            report_fn = getattr(client, "identity_report", None) if client is not None else None
            if callable(report_fn):
                try:
                    report = report_fn()
                except Exception:  # pragma: no cover - audit must not mask a run
                    return {}
                return report if isinstance(report, dict) else {}
        return {}

    def _shared_quota_report(self) -> Optional[dict]:
        """Shared public free-trial quota snapshot when the lane exposes one."""
        for client in (self.adv_client, self.judge_client):
            quota_fn = getattr(client, "quota_report", None) if client is not None else None
            if callable(quota_fn):
                try:
                    report = quota_fn()
                except Exception:  # pragma: no cover - audit must not mask a run
                    return {}
                return report if isinstance(report, dict) else {}
        return {}

    def finalize(self, status: str, *, results: Optional[dict] = None,
                 total_duration_ms: Optional[float] = None,
                 error_category: Optional[str] = None,
                 pricing: Optional[dict] = None) -> dict:
        if status not in ("completed", "failed"):
            raise ValueError("status must be 'completed' or 'failed'.")
        duration = total_duration_ms
        if duration is None:
            duration = (time.monotonic() - self._start_monotonic) * 1000.0
        analysis_results = results if isinstance(results, dict) else self._load_partial_results()
        order = self.advocate_order
        if order is None and isinstance(analysis_results, dict):
            order = analysis_results.get("advocate_order_shown_to_judges")
        with self.lock:
            context_doc = self._context_document()
        isolation = inspect_context_isolation(
            context_doc, results=analysis_results, expected_order=order
        )
        trace = build_evidence_trace(
            analysis_results, trial_id=self.trial_id, run_status=status
        )
        records = self._call_records_from_disk()
        metrics = compute_metrics(
            call_records=records,
            isolation_report=isolation,
            evidence_trace=trace,
            total_duration_ms=duration,
            trial_id=self.trial_id,
            pricing=pricing if pricing is not None else self.pricing,
        )
        metrics["execution_limits"] = self.limits.snapshot()
        metrics["model_calls_reserved"] = self.call_budget.used
        identity_report = self._identity_report()
        if identity_report:
            metrics["model_identity"] = {
                "aggregate_status": identity_report.get("aggregate_status"),
                "identity_source": identity_report.get("identity_source"),
                "enforce_model_identity": identity_report.get("enforce_model_identity"),
                "checked": identity_report.get("checked", 0),
                "mismatches": identity_report.get("mismatches", 0),
                "per_participant": identity_report.get("per_participant", {}),
                "distinct_requested_participant_models": identity_report.get(
                    "distinct_requested_participant_models"
                ),
                "distinct_verified_participant_models": identity_report.get(
                    "distinct_verified_participant_models"
                ),
            }
        shared_quota = self._shared_quota_report()
        if shared_quota:
            metrics["shared_quota"] = shared_quota
        if getattr(self.adv_client, "model_selection", None):
            metrics.update(model=self.adv_client.model, model_selection=self.adv_client.model_selection,
                           responding_models=sorted({rec["responding_model"] for rec in records
                                                     if rec.get("responding_model")}),
                           outbound_requests=self.adv_client.used)
        _write_json(self.out_dir / ISOLATION_FILENAME, isolation)
        _write_json(self.out_dir / EVIDENCE_FILENAME, trace)
        _write_json(self.out_dir / METRICS_FILENAME, metrics)

        manifest_fields = {
            "schema_version": SCHEMA_VERSION,
            "case_id": CASE_ID,
            "trial_id": self.trial_id,
            "run_id": self.out_dir.name,
            "status": status,
            "execution_mode": self._combined_execution_mode(results),
            "timestamp": utc_timestamp(),
            "app_version": APP_VERSION,
            "git": _git_state(),
            "charge_sheet_sha256": sha256_text(render_charge_sheet()),
            "charge_sheet_submission": self.submission,
            "review_policy": self.review_policy,
            "semantic_review_status": "not_performed" if self.review_policy == "standard_academic" else "performed",
            "profile_hashes": _profile_hashes(),
            "prompt_hashes": (results.get("prompt_hashes")
                              if isinstance(results, dict) and isinstance(results.get("prompt_hashes"), dict)
                              else _default_prompt_hashes()),
            "model_config": (
                results.get("provider_config") if isinstance(results, dict)
                and isinstance(results.get("provider_config"), dict)
                else {"advocates": self._adv_snapshot, "judges": self._judge_snapshot}
            ),
            "seed": (results.get("seed") if isinstance(results, dict) else self.seed),
            "advocate_order_shown_to_judges": order or list(ADVOCATES),
            "reviewed": bool(results.get("reviewed")) if isinstance(results, dict) else False,
            "review_provenance": (
                results.get("review_provenance") if isinstance(results, dict)
                and isinstance(results.get("review_provenance"), dict)
                else {"type": "withheld_or_incomplete", "simulated": None,
                      "semantic_approval": False,
                      "human_verification": "not_performed"}
            ),
            "semantic_approval": (
                bool(results.get("semantic_approval"))
                if isinstance(results, dict) and "semantic_approval" in results else False
            ),
            "human_verified": False,
            "human_verification": "not_performed",
            "execution_limits": self.limits.snapshot(),
            "model_calls_reserved": self.call_budget.used,
            "metrics_summary": {
                "counts": metrics.get("counts"),
                "total_duration_ms": metrics.get("total_duration_ms"),
                "isolation_overall": metrics.get("isolation", {}).get("overall"),
                "tokens_available": metrics.get("tokens", {}).get("available"),
            },
        }
        if error_category:
            manifest_fields["error_category"] = sanitize_visible_text(str(error_category))
        routing_record = (
            results.get("model_routing") if isinstance(results, dict)
            and isinstance(results.get("model_routing"), dict) else None
        )
        if routing_record is None and identity_report:
            routing_record = {
                "execution_version": identity_report.get("execution_version"),
                "identity_aggregate_status": identity_report.get("aggregate_status"),
                "identity_checked": identity_report.get("checked", 0),
                "identity_source": identity_report.get("identity_source"),
                "distinct_requested_participant_models": identity_report.get(
                    "distinct_requested_participant_models"
                ),
                "distinct_verified_participant_models": identity_report.get(
                    "distinct_verified_participant_models"
                ),
            }
        if routing_record is not None:
            manifest_fields["execution_routing"] = {
                "execution_version": routing_record.get("execution_version"),
                "reviewer_model": routing_record.get("reviewer_model"),
                "distinct_participant_models": routing_record.get(
                    "distinct_participant_models"
                ),
                "identity_aggregate_status": routing_record.get(
                    "identity_aggregate_status"
                ),
                "identity_checked": routing_record.get("identity_checked", 0),
                "identity_violations": routing_record.get("identity_violations", []),
                "identity_source": routing_record.get("identity_source"),
                "distinct_requested_participant_models": routing_record.get(
                    "distinct_requested_participant_models"
                ),
                "distinct_verified_participant_models": routing_record.get(
                    "distinct_verified_participant_models"
                ),
                "prompt_version": routing_record.get("prompt_version"),
                "shared_quota": routing_record.get("shared_quota") or shared_quota,
            }
        if isinstance(results, dict) and isinstance(results.get("synthetic_demo"), dict):
            manifest_fields["synthetic_demo"] = results["synthetic_demo"]
        return write_manifest(self.out_dir, manifest_fields)


__all__ = [
    "AUDIT_SCHEMA_VERSION",
    "APP_VERSION",
    "CallObserver",
    "TrialAudit",
    "artifact_checksums",
    "build_audit_bundle",
    "build_evidence_trace",
    "canonical_json",
    "collect_bundle_files",
    "compute_metrics",
    "effective_generation_settings",
    "export_audit_bundle",
    "generate_call_id",
    "generate_trial_id",
    "inspect_context_isolation",
    "provider_name",
    "sha256_file",
    "sha256_json",
    "sha256_text",
    "verify_manifest",
    "verify_provider_request",
]
