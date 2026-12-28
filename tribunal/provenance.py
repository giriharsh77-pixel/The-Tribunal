"""Provenance metadata helpers for saved runs and evaluations.

All values produced here are safe to persist: no API keys, authorization
headers or raw provider response bodies are included.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import prompts
from .profiles import JUDGES

SCHEMA_VERSION = 2
MIN_VALID_OBSERVATIONS = 2


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def prompt_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def judge_prompt_hashes() -> Dict[str, str]:
    """Canonical SHA-256 for each judge prompt variant across all judge slots."""
    out = {}
    for variant in prompts.JUDGE_VARIANTS:
        canonical = json.dumps(
            {k: prompts.judge_system(k, JUDGES[k], variant) for k in JUDGES},
            sort_keys=True,
            ensure_ascii=False,
        )
        out[variant] = prompt_digest(canonical)
    return out


def execution_mode(client: Any) -> str:
    explicit = getattr(client, "execution_mode", None)
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip().lower()
    # Clients without explicit mode metadata: HTTP providers expose ``cfg`` (or a
    # base_url); deterministic/test clients are offline mocks.
    if getattr(client, "cfg", None) is not None or getattr(client, "base_url", None):
        return "live"
    return "mock"


def client_snapshot(client: Any) -> Dict[str, Any]:
    cfg = getattr(client, "cfg", None)
    snapshot = cfg.snapshot() if cfg is not None and hasattr(cfg, "snapshot") else {}
    snapshot = dict(snapshot)
    snapshot["model"] = getattr(client, "model", snapshot.get("model", "?"))
    snapshot["execution_mode"] = execution_mode(client)
    assignment = getattr(client, "model_assignment", None)
    if assignment is not None and hasattr(assignment, "to_record"):
        record = assignment.to_record()
        snapshot["execution_version"] = record["execution_version"]
        snapshot["participant_models"] = record["participant_models"]
        snapshot["distinct_participant_models"] = record["distinct_participant_models"]
        reviewer_model = getattr(client, "reviewer_model", None)
        if reviewer_model:
            snapshot["reviewer_model"] = reviewer_model
        identity_source = getattr(client, "identity_source", None)
        if identity_source:
            snapshot["model_identity_source"] = identity_source
    if getattr(client, "model_selection", None):
        policy = "public_hybrid" if getattr(client, "settings", None) is not None and getattr(
            client.settings, "hybrid_enabled", False) and client.settings.version == "multi_llm" else "public_free_only"
        snapshot.update(model_selection=client.model_selection, execution_policy=policy,
                        max_http_attempts=1)
        if "participant_models" not in snapshot:
            # Routed clients already publish the full participant assignment.
            snapshot["requested_model"] = client.model
    return snapshot


def generator_models_from_result(result: dict) -> List[str]:
    models = set()

    def collect(value) -> None:
        if isinstance(value, str):
            if value:
                models.add(value)
        elif isinstance(value, dict):
            for item in value.values():
                collect(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                collect(item)

    explicit = result.get("generator_models")
    if isinstance(explicit, (dict, list, tuple)):
        collect(explicit)
    # Role labels are a summary of the same models. Only fall back to them when
    # no structured generator_models entry exists, so routed multi-model runs are
    # not double-counted as one comma-joined label.
    if not models:
        for key in ("advocate_model", "judge_model"):
            value = result.get(key)
            if isinstance(value, str) and value:
                models.add(value)
    if not models:
        for group in ("advocates", "judges"):
            for rec in (result.get(group) or {}).values():
                value = rec.get("model") if isinstance(rec, dict) else None
                if isinstance(value, str) and value:
                    models.add(value)
    return sorted(models)


def source_run_provenance(run_dir: Path, result: dict) -> Dict[str, Any]:
    reviewed = result.get("reviewed")
    reviewed_value = reviewed if isinstance(reviewed, bool) else None
    schema_version = result.get("schema_version")
    return {
        "run_id": Path(run_dir).name,
        "schema_version": schema_version if isinstance(schema_version, int) else 1,
        "reviewed": reviewed_value,
        "review_status": (
            "reviewed" if reviewed_value is True
            else "unreviewed" if reviewed_value is False
            else "unknown (legacy artifact)"
        ),
        "execution_mode": result.get("execution_mode") or "unknown",
        "generator_models": generator_models_from_result(result),
        "prompt_version": result.get("prompt_version"),
        "model_selection": {
            role: config["model_selection"] for role, config in
            (result.get("provider_config") or {}).items()
            if isinstance(config, dict) and "model_selection" in config
        },
    }
