"""Server-only OpenRouter free lane. No generic provider resolution or HTTP redirects.

Turn 07B serves both execution versions from this one lane:

* Version 1 (``single_llm``) — one explicitly configured fixed ``vendor/model:free``
  identifier plays all seven participants.
* Version 2 (``multi_llm``) — seven explicitly configured fixed
  ``vendor/model:free`` identifiers play the seven participants, one distinct
  underlying model each.

Both versions share one repository, one pipeline and one free lane. Only the
participant model assignment differs. Everything else — prompts, evidence rules,
validation, review, repair, profiles, output formats and procedures — is
identical and lives outside this module.

Cost protection is one shared trial: every participant client and the reviewer
client hold the same lease, call budget, deadline, request window, cooldown and
provider backoff. Nothing here multiplies quota across the seven participants.

All configuration is read from server-side secrets/environment only. Model
identifiers are never accepted from a browser, request body or query string.
"""
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from http.client import HTTPSConnection, HTTPException
import json
import re
import socket
import threading
import time
from typing import Dict, Optional

from .llm import LLMError, _notify_request, _notify_response, config_lookup, sanitize_visible_text
from .routing import (
    EXECUTION_VERSIONS,
    PARTICIPANTS,
    RoutedClient,
    build_assignment,
    build_routed_client,
    canonical_model_identity,
    is_auto_routing_model,
    normalize_execution_version,
)
from .safeguards import ExecutionLimits, MIN_STANDARD_MODEL_CALLS


HOST = "openrouter.ai"
PATH = "/api/v1/chat/completions"
ROOT = "https://openrouter.ai/api/v1"
FREE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*:free")
PAID_KANT_MODEL = "openai/gpt-4.1-mini"
PAID_MODELS = {
    "kant": "openai/gpt-4.1-mini",
    "mill": "openai/gpt-4.1-nano",
    "arendt": "google/gemma-4-31b-it",
}
PAID_PRICES = {
    "kant": (0.40, 1.60),
    "mill": (0.10, 0.40),
    "arendt": (0.13, 0.40),
}


class _JSONObject(list):
    """Preserve object-vs-array distinction while checking duplicate keys."""

# Server-side configuration keys. Values are fixed vendor/model:free identifiers
# chosen by an administrator; no placeholder, auto router or paid model is
# accepted, and no default is invented here.
SINGLE_MODEL_KEY = "TRIBUNAL_PUBLIC_SINGLE_MODEL"
REVIEWER_MODEL_KEY = "TRIBUNAL_PUBLIC_REVIEWER_MODEL"
PUBLIC_MODEL_KEYS: Dict[str, str] = {
    participant: "TRIBUNAL_PUBLIC_MODEL_" + participant.upper()
    for participant in PARTICIPANTS
}

# Documentation placeholders that must never reach a live request.
_PLACEHOLDER_MARKERS = ("replace-", "replace_with", "example", "your-", "xxxx", "<", "{")


def free_model(model):
    return model == "openrouter/free" or bool(FREE_ID.fullmatch(model))


def _public_http_category(status: int) -> str:
    return {
        400: "invalid_request", 401: "authentication_failure",
        402: "insufficient_credits", 403: "provider_policy_rejection",
        404: "invalid_model_identifier", 408: "request_timeout",
        429: "rate_limit",
    }.get(status, "http_server_error" if status >= 500 else "public_unavailable")


class PublicError(LLMError):
    def __init__(self, status, message, category="public_unavailable", *,
                 diagnostics=None, retryable=False):
        super().__init__(message, category=category, retryable=False,
                         status=diagnostics.get("http_status") if isinstance(diagnostics, dict) else None,
                         diagnostics=diagnostics)
        self.readiness = status
        self.retryable = retryable


def _validate_free_id(value, field_name: str) -> str:
    """One fixed free model identifier, or a sanitized configuration failure."""
    if not isinstance(value, str) or not value.strip():
        raise PublicError(
            "Configuration required",
            f"{field_name} must be set to one fixed free model identifier of the "
            "form vendor/model:free.",
        )
    text = value.strip()
    low = text.lower()
    if any(marker in low for marker in _PLACEHOLDER_MARKERS):
        raise PublicError(
            "Configuration required",
            f"{field_name} is a documentation placeholder; replace it with a real "
            "fixed vendor/model:free identifier.",
        )
    if is_auto_routing_model(text) or "*" in text:
        raise PublicError(
            "Configuration required",
            f"{field_name} selects an automatic routing policy instead of one "
            "identifiable model; configure one fixed vendor/model:free identifier.",
        )
    if not FREE_ID.fullmatch(text) or sanitize_visible_text(text) != text:
        raise PublicError(
            "Configuration required",
            f"{field_name} {text!r} is malformed or not a free model; expected one "
            "fixed vendor/model:free identifier.",
        )
    return text


@dataclass(frozen=True)
class Settings:
    """Resolved server-side public-lane configuration for one execution version.

    ``model``/``version``/``models``/``reviewer_model`` describe the selected
    version: the legacy single-model lane keeps ``version`` ``None`` and an empty
    ``models`` mapping so existing deployments behave exactly as before.
    """

    model: str
    key: str = field(repr=False)
    limits: ExecutionLimits
    cooldown: int
    version: Optional[str] = None
    models: Dict[str, str] = field(default_factory=dict)
    reviewer_model: Optional[str] = None
    max_tokens: int = 4096
    reasoning_enabled: Optional[bool] = None
    json_mode: bool = False
    omit_reasoning_models: tuple = ()
    model_max_tokens: Dict[str, int] = field(default_factory=dict)
    hybrid_enabled: bool = False
    paid_model: Optional[str] = None
    paid_models: Dict[str, str] = field(default_factory=dict)
    paid_max_calls: int = 0
    paid_max_tokens: int = 4096
    paid_max_input_tokens: int = 16000
    paid_budget_usd: float = 0.50
    allow_in_memory_paid_budget: bool = False

    @classmethod
    def load(cls, secrets, env=None, version=None):
        def get(name, default=""):
            return config_lookup(name, secrets=secrets, env=env) or default

        def number(name, default, low, high):
            value = get("TRIBUNAL_PUBLIC_" + name, str(default))
            if not re.fullmatch(r"[0-9]{1,6}", value) or not low <= int(value) <= high:
                raise PublicError("Configuration required", f"Set public {name} to {low}–{high}.")
            return int(value)

        if get("TRIBUNAL_PUBLIC_FREE_ENABLED").lower() != "true":
            raise PublicError("Configuration required", "Public free execution is disabled by the server.")
        key = get("OPENROUTER_API_KEY")
        if not key or key.startswith("replace-"):
            raise PublicError("Configuration required", "Configure the server's OpenRouter key.")
        if get("TRIBUNAL_BASE_URL", ROOT).rstrip("/") != ROOT:
            raise PublicError("Configuration required", "Remove the conflicting endpoint override.")

        # The legacy single-model selector is still validated whenever it is set,
        # so a stale or paid value never hides behind a version configuration.
        legacy_model = get("TRIBUNAL_PUBLIC_FREE_MODEL", "openrouter/free")
        if (not free_model(legacy_model) or sanitize_visible_text(legacy_model) != legacy_model
                or key in legacy_model):
            raise PublicError(
                "Configuration required",
                "Select openrouter/free or a fixed vendor/model:free.",
            )

        resolved_version = None
        if version is not None:
            try:
                resolved_version = normalize_execution_version(version)
            except LLMError as exc:
                raise PublicError(
                    "Configuration required", sanitize_visible_text(str(exc))
                ) from None
        hybrid_enabled = get("TRIBUNAL_PUBLIC_HYBRID_ENABLED").lower() == "true"

        model = legacy_model
        models: Dict[str, str] = {}
        reviewer_model: Optional[str] = None
        paid_models: Dict[str, str] = {}

        if resolved_version == "single_llm":
            single = get(SINGLE_MODEL_KEY)
            if not single:
                raise PublicError(
                    "Configuration required",
                    f"{SINGLE_MODEL_KEY} must be set to one fixed vendor/model:free "
                    "identifier; Version 1 plays all seven participants with one model.",
                )
            model = _validate_free_id(single, SINGLE_MODEL_KEY)
            if key in model:
                raise PublicError("Configuration required", f"{SINGLE_MODEL_KEY} is not a valid model identifier.")
            models = dict.fromkeys(PARTICIPANTS, model)
            reviewer_model = _reviewer_from(get, key)
        elif resolved_version == "multi_llm":
            model = ""
            missing = []
            for participant in PARTICIPANTS:
                field_name = PUBLIC_MODEL_KEYS[participant]
                raw = get(field_name)
                if not raw:
                    missing.append(participant)
                    continue
                if hybrid_enabled and participant in PAID_MODELS and raw == PAID_MODELS[participant]:
                    value = raw
                else:
                    value = _validate_free_id(raw, field_name)
                if key in value:
                    raise PublicError("Configuration required", f"{field_name} is not a valid model identifier.")
                models[participant] = value
            if missing:
                detail = ", ".join(
                    f"{participant} ({PUBLIC_MODEL_KEYS[participant]})"
                    for participant in missing
                )
                raise PublicError(
                    "Configuration required",
                    "multi_llm is missing a free model for " + detail
                    + "; Version 2 needs one fixed vendor/model:free identifier for "
                    "each of the seven participants.",
                )
            seen: Dict[str, str] = {}
            duplicates = []
            for participant in PARTICIPANTS:
                identity = canonical_model_identity(models[participant])
                if identity in seen:
                    duplicates.append(f"{seen[identity]} and {participant} -> {identity}")
                else:
                    seen[identity] = participant
            if duplicates:
                raise PublicError(
                    "Configuration required",
                    "multi_llm needs seven distinct underlying models; duplicate "
                    "participant model assignment(s): " + "; ".join(duplicates) + ".",
                )
            paid_models = {}
            if hybrid_enabled:
                for participant, approved in PAID_MODELS.items():
                    configured = get(
                        "TRIBUNAL_PUBLIC_PAID_MODEL_" + participant.upper(),
                        get("TRIBUNAL_PUBLIC_PAID_MODEL", "") if participant == "kant" else "",
                    )
                    if models.get(participant) != approved or configured != approved:
                        raise PublicError(
                            "Configuration required",
                            f"TRIBUNAL_PUBLIC_MODEL_{participant.upper()} and "
                            f"TRIBUNAL_PUBLIC_PAID_MODEL_{participant.upper()} must both be {approved}.",
                        )
                    paid_models[participant] = configured
            reviewer_model = _reviewer_from(get, key)
        elif version is None:
            reviewer_model = None

        def flag(name, default=None):
            raw = get("TRIBUNAL_PUBLIC_" + name, "")
            if raw == "":
                return default
            if raw.lower() not in ("true", "false"):
                raise PublicError("Configuration required", f"Set public {name} to true or false.")
            return raw.lower() == "true"

        raw_omit = get("TRIBUNAL_PUBLIC_OMIT_REASONING_MODELS", "")
        omit_reasoning_models = tuple(
            _validate_free_id(value.strip(), "TRIBUNAL_PUBLIC_OMIT_REASONING_MODELS")
            for value in raw_omit.split(",") if value.strip()
        )
        raw_budgets = get("TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS", "")
        model_max_tokens: Dict[str, int] = {}
        if raw_budgets:
            try:
                pairs = json.loads(raw_budgets, object_pairs_hook=_JSONObject)
            except (TypeError, ValueError, json.JSONDecodeError):
                raise PublicError("Configuration required",
                                  "TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS must be a JSON object.") from None
            if not isinstance(pairs, _JSONObject):
                raise PublicError("Configuration required",
                                  "TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS must be a JSON object.")
            for model_id, budget in pairs:
                if not isinstance(model_id, str) or model_id in model_max_tokens:
                    raise PublicError("Configuration required",
                                      "Model token budget keys must be unique fixed free model identifiers.")
                model_id = _validate_free_id(model_id, "TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS")
                if isinstance(budget, bool) or not isinstance(budget, int) or not 1 <= budget <= 16384:
                    raise PublicError("Configuration required",
                                      "Model token budgets must be integers from 1 through 16384.")
                model_max_tokens[model_id] = budget
        paid_model = get("TRIBUNAL_PUBLIC_PAID_MODEL", "")
        if resolved_version == "multi_llm" and not hybrid_enabled:
            for participant, approved in PAID_MODELS.items():
                configured = get("TRIBUNAL_PUBLIC_PAID_MODEL_" + participant.upper(), "")
                if configured and configured != approved:
                    raise PublicError("Configuration required", "Unauthorized paid model.")
        allow_in_memory = flag("ALLOW_IN_MEMORY_PAID_BUDGET", False)
        if resolved_version == "multi_llm" and hybrid_enabled and not allow_in_memory:
            raise PublicError("Configuration required",
                              "Set TRIBUNAL_PUBLIC_ALLOW_IN_MEMORY_PAID_BUDGET=true; "
                              "durable paid accounting is unavailable.")
        paid_max_calls = number("PAID_MAX_CALLS", 2, 0, 2)
        paid_max_tokens = number("PAID_MAX_TOKENS", 4096, 1, 4096)
        paid_max_input_tokens = number("PAID_MAX_INPUT_TOKENS", 16000, 1, 16000)
        raw_budget = get("TRIBUNAL_PUBLIC_PAID_BUDGET_USD", "0.50")
        try:
            paid_budget_usd = float(raw_budget)
        except (TypeError, ValueError):
            raise PublicError("Configuration required", "Paid budget must be a positive number.") from None
        if not 0 < paid_budget_usd <= 0.50:
            raise PublicError("Configuration required", "Paid budget must be between 0 and 0.50 USD.")

        limits = ExecutionLimits(max_model_calls=number("MAX_CALLS", 24, MIN_STANDARD_MODEL_CALLS, 60),
                                 max_retries=number("MAX_RETRIES", 2, 0, 5),
                                 request_timeout_seconds=number("REQUEST_TIMEOUT_SECONDS", 60, 1, 120),
                                 max_trial_seconds=number("TRIAL_TIMEOUT_SECONDS", 300, 1, 600),
                                 max_concurrent_trials=1)
        return cls(model, key, limits, number("COOLDOWN_SECONDS", 300, 1, 86400),
                   version=resolved_version, models=models,
                   reviewer_model=reviewer_model,
                    max_tokens=number("MAX_TOKENS", 8192, 1, 16384),
                   reasoning_enabled=flag("REASONING_ENABLED"),
                   json_mode=bool(flag("JSON_MODE", False)),
                     omit_reasoning_models=omit_reasoning_models,
                     model_max_tokens=model_max_tokens,
                     hybrid_enabled=hybrid_enabled, paid_model=paid_model or None,
                     paid_models=paid_models,
                     paid_max_calls=paid_max_calls, paid_max_tokens=paid_max_tokens,
                     paid_max_input_tokens=paid_max_input_tokens,
                     paid_budget_usd=paid_budget_usd,
                     allow_in_memory_paid_budget=allow_in_memory)

    def assignment(self, version=None):
        """The shared model-assignment contract for this configuration."""
        try:
            resolved = normalize_execution_version(
                version if version is not None else self.version
            )
        except LLMError as exc:
            raise PublicError(
                "Configuration required", sanitize_visible_text(str(exc))
            ) from None
        if resolved == "single_llm":
            single = self.models.get(PARTICIPANTS[0]) or self.model
            if not single:
                raise PublicError(
                    "Configuration required",
                    f"{SINGLE_MODEL_KEY} is required to build the Version 1 assignment.",
                )
            return build_assignment("single_llm", model=single)
        if not self.models:
            raise PublicError(
                "Configuration required",
                "Version 2 requires seven configured participant models.",
            )
        return build_assignment("multi_llm", models=dict(self.models))


def _reviewer_from(get, key: str) -> str:
    raw = get(REVIEWER_MODEL_KEY)
    if not raw:
        raise PublicError(
            "Configuration required",
            f"{REVIEWER_MODEL_KEY} must be set to one fixed vendor/model:free "
            "identifier; the reviewer model is explicit, fixed and identical in "
            "both execution versions.",
        )
    value = _validate_free_id(raw, REVIEWER_MODEL_KEY)
    if key in value:
        raise PublicError("Configuration required", f"{REVIEWER_MODEL_KEY} is not a valid model identifier.")
    return value


class PublicTrial:
    """The single shared lease: one budget, one deadline for all seven+one clients."""

    __slots__ = ("settings", "used", "paid_used", "paid_by_participant",
                 "started_at", "deadline")

    def __init__(self, settings: Settings):
        self.settings = settings
        self.used = 0
        self.paid_used = 0
        self.paid_by_participant = {}
        self.started_at = time.monotonic()
        self.deadline = self.started_at + settings.limits.max_trial_seconds


class PublicQuota:
    """One active lease; the request window and provider backoff outlive each lease."""
    def __init__(self):
        self.lock = threading.Lock()
        self.active = None
        self.requests = deque()
        self.blocked_until = 0

    def check_window(self, now):
        while self.requests and self.requests[0] <= now - 60:
            self.requests.popleft()
        if now < self.blocked_until or len(self.requests) >= 15:
            raise PublicError(
                "Quota exhausted",
                "Quota exhausted: the shared request window or provider backoff is "
                "active. Wait for it to expire before starting again.",
                "public_quota",
            )

    def check_start(self, cooldown_until):
        if self.active is not None:
            raise PublicError("Trial already running", "Wait for the active public trial to finish.")
        now = time.monotonic()
        self.check_window(now)
        if now < cooldown_until:
            raise PublicError("Temporarily unavailable", "Session cooldown active. Try again later.")

    def reserve(self, client, *, clock=None, wait=None):
        # Resolve defaults at call time so tests and embedders can inject a
        # deterministic clock/sleeper without changing production behavior.
        clock = time.monotonic if clock is None else clock
        wait = time.sleep if wait is None else wait
        trial = getattr(client, "trial", None)
        if not isinstance(trial, PublicTrial):
            raise PublicError("Temporarily unavailable", "Public trial expired or is inactive.")
        while True:
            with self.lock:
                now = clock()
                if self.active is not trial or now >= trial.deadline:
                    raise PublicError("Temporarily unavailable", "Public trial expired or is inactive.")
                if trial.used >= trial.settings.limits.max_model_calls:
                    raise PublicError("Quota exhausted", "Trial call budget exhausted.", "call_limit_exceeded")
                while self.requests and self.requests[0] <= now - 60:
                    self.requests.popleft()
                blocked_until = self.blocked_until
                if now < blocked_until or len(self.requests) >= 15:
                    earliest = max(
                        blocked_until,
                        (self.requests[0] + 60) if len(self.requests) >= 15 else now,
                    )
                    remaining = trial.deadline - now
                    if earliest > now and earliest - now < remaining:
                        delay = earliest - now
                    else:
                        raise PublicError("Quota exhausted", "Quota exhausted: trial request window or deadline exhausted.",
                                          "public_quota")
                else:
                    self.requests.append(now)
                    trial.used += 1
                    return
            wait(delay)
            # Reacquire and re-evaluate every condition after waiting.

    def backoff(self, header):
        try:
            seconds = int(header)
        except (TypeError, ValueError):
            try:
                seconds = parsedate_to_datetime(header).timestamp() - time.time()
            except (TypeError, ValueError, OverflowError, AttributeError):
                seconds = 60
        with self.lock:
            self.blocked_until = max(self.blocked_until, time.monotonic() + max(1, seconds))

    def reserve_paid(self, client):
        with self.lock:
            if client.trial is not self.active:
                raise PublicError("Temporarily unavailable", "Public trial expired or is inactive.")
            total_paid_limit = client.settings.paid_max_calls * len(PAID_MODELS)
            participant_used = client.trial.paid_by_participant.get(client.participant, 0)
            if (client.trial.paid_used >= total_paid_limit
                    or participant_used >= client.settings.paid_max_calls):
                raise PublicError("Quota exhausted", "Paid participant request limit exhausted.",
                                  "paid_call_limit")
            client.trial.paid_used += 1
            client.trial.paid_by_participant[client.participant] = participant_used + 1


quota = PublicQuota()


class HybridBudget:
    """Process-wide conservative paid reservation; durable storage is unavailable."""
    def __init__(self):
        self.lock = threading.Lock()
        self.reserved = 0.0

    def reserve(self, amount, limit):
        with self.lock:
            if self.reserved + amount > limit:
                raise PublicError("Quota exhausted", "Hybrid paid budget exhausted.", "paid_budget_exhausted")
            self.reserved += amount


hybrid_budget = HybridBudget()


def _quota_report(trial: PublicTrial) -> dict:
    """Shared-quota snapshot for context, metrics, manifest and report."""
    now = time.monotonic()
    with quota.lock:
        window = sum(1 for stamp in quota.requests if stamp > now - 60)
        blocked = now < quota.blocked_until
        active = quota.active is trial
    return {
        "scope": "one_shared_public_trial",
        "execution_version": trial.settings.version,
        "max_model_calls": trial.settings.limits.max_model_calls,
        "outbound_requests": trial.used,
        "requests_last_minute": window,
        "rate_limit_per_minute": 15,
        "provider_backoff_active": blocked,
        "reasoning_enabled": trial.settings.reasoning_enabled,
        "reasoning_omitted_models": list(trial.settings.omit_reasoning_models),
        "global_max_tokens": trial.settings.max_tokens,
        "model_max_tokens": dict(trial.settings.model_max_tokens),
        "active_lease": active,
        "deadline_remaining_seconds": round(max(0.0, trial.deadline - now), 1),
        "note": (
            "One lease, one budget and one request window are shared by all seven "
            "participant clients and the reviewer client; quota is never multiplied."
        ),
    }


def _ready_reason(cfg: Settings) -> str:
    if cfg.version == "single_llm":
        scope = f"{cfg.models[PARTICIPANTS[0]]} for all seven participants"
    elif cfg.version == "multi_llm":
        scope = (
            "public hybrid execution — three operator-funded judges"
            if cfg.hybrid_enabled else
            "public free-only execution — seven distinct fixed free models"
        )
    else:
        scope = cfg.model
    return (
        f"{scope}: free capacity is not guaranteed and provider availability is "
        "not verified without a live call."
    )


def readiness(secrets, *, confirmed, cooldown_until=0, env=None, version=None,
              identity_report=None):
    """Version-aware readiness. Zero network calls; reasons are sanitized."""
    try:
        cfg = Settings.load(secrets, env=env, version=version)
    except PublicError as exc:
        return exc.readiness, str(exc)
    if confirmed is not True:
        return "Confirmation required", "Confirm this trial to use public requests."
    now = time.monotonic()
    with quota.lock:
        active = quota.active
        if active is not None:
            if active.used >= active.settings.limits.max_model_calls:
                return ("Quota exhausted",
                        "The shared public trial call budget is exhausted.")
            return "Trial already running", "Wait for the active public trial to finish."
        if now < quota.blocked_until:
            return ("Temporarily unavailable",
                    "Provider backoff is active; this free model is temporarily "
                    "unavailable.")
        try:
            quota.check_window(now)
        except PublicError:
            return ("Quota exhausted",
                    "The shared request window is exhausted; wait for it to reset.")
        if now < cooldown_until:
            return "Temporarily unavailable", "Session cooldown active. Try again later."
    if isinstance(identity_report, dict):
        state = identity_report.get("aggregate_status")
        if state == "FAILED":
            return (
                "Temporarily unavailable",
                "A responding model did not match its assignment; investigate the "
                "identity mismatch before starting another version run.",
            )
        if state == "UNVERIFIED":
            return (
                "Temporarily unavailable",
                "Identity verification incomplete: the responding model was not "
                "confirmed on every call.",
            )
    return "Ready", _ready_reason(cfg)


def version_readiness(secrets, *, confirmed, cooldown_until=0, env=None,
                      identity_report=None) -> dict:
    """Readiness for both execution versions; an incomplete Version 2 never hides Version 1."""
    report = {}
    for version in EXECUTION_VERSIONS:
        status, reason = readiness(
            secrets, confirmed=confirmed, cooldown_until=cooldown_until, env=env,
            version=version, identity_report=identity_report,
        )
        report[version] = {
            "status": status,
            "ready": status == "Ready",
            "reason": reason,
        }
    return report


@contextmanager
def public_trial(secrets, *, confirmed, cooldown_until=0, env=None, version=None):
    cfg = Settings.load(secrets, env=env, version=version)
    if confirmed is not True:
        raise PublicError("Confirmation required", "Confirm the public trial first.")
    trial = PublicTrial(cfg)
    if cfg.version is None:
        client = PublicClient(cfg, trial=trial)
    else:
        assignment = cfg.assignment(cfg.version)

        def factory(participant, model, provider, options):
            return PublicClient(cfg, trial=trial, model=model, participant=participant)

        client = build_routed_client(
            assignment,
            client_factory=factory,
            reviewer_model=cfg.reviewer_model,
            client_type=PublicRoutedClient,
        )
    with quota.lock:
        quota.check_start(cooldown_until)
        quota.active = trial
    try:
        yield client
    finally:
        with quota.lock:
            if quota.active is trial:
                quota.active = None


class PublicClient:
    provider = "openrouter"
    execution_mode = "live"
    temperature = 0.7
    def __init__(self, settings: Settings, trial: Optional[PublicTrial] = None,
                 model: Optional[str] = None, participant: Optional[str] = None):
        self.settings = settings
        self.trial = trial if trial is not None else PublicTrial(settings)
        self.approved_model = settings.model if model is None else model
        self._original_model = self.approved_model
        self.participant = participant
        self.model = self.approved_model
        self.model_selection = "free_router" if self.model == "openrouter/free" else (
            "fixed_paid" if self.model in PAID_MODELS.values() else "fixed_free"
        )
        self.max_tokens = settings.max_tokens
        self.model_max_tokens = settings.model_max_tokens
        self._recovery_429 = 0
        self.effective_max_tokens = min(
            self.max_tokens, self.model_max_tokens.get(self.model, self.max_tokens)
        )
        self.reasoning_enabled = settings.reasoning_enabled
        # Flint rejected the optional reasoning parameter in the observed
        # diagnostic.  Other models can be administrator-listed without
        # changing the global Version 1 setting.
        self.reasoning_omitted = (
            self.model == "recursive/flint-v1.1:free"
            or self.model in settings.omit_reasoning_models
        )
        self.json_mode = settings.json_mode
        self.is_paid = self.model in PAID_MODELS.values()

    @property
    def used(self) -> int:
        return self.trial.used

    @property
    def deadline(self) -> float:
        return self.trial.deadline

    def quota_report(self) -> dict:
        return _quota_report(self.trial)

    def complete(self, system, user, temperature=None):
        cfg = self.settings
        paid_authorized = (
            cfg.version == "multi_llm" and cfg.hybrid_enabled
            and cfg.allow_in_memory_paid_budget
            and self.participant in PAID_MODELS
            and self.model == PAID_MODELS.get(self.participant)
            and self._original_model == self.model
            and cfg.paid_models.get(self.participant) == self.model
            and cfg.models.get(self.participant) == self.model
        )
        if self.model != self.approved_model or not free_model(self.model):
            if not paid_authorized:
                raise PublicError("Configuration required", "Unapproved model at request boundary.")
        if self.is_paid and not paid_authorized:
            raise PublicError("Configuration required", "Paid model is not authorized for this participant.")
        if self.is_paid:
            serialized_messages = json.dumps(
                [{"role": "system", "content": system}, {"role": "user", "content": user}],
                ensure_ascii=False,
            ).encode("utf-8")
            input_tokens = (len(serialized_messages) + 2) // 3
            if input_tokens > cfg.paid_max_input_tokens:
                raise PublicError("Configuration required", "Paid request exceeds input token limit.",
                                  "paid_input_limit")
            input_price, output_price = PAID_PRICES[self.participant]
            estimated = (cfg.paid_max_input_tokens * input_price +
                         cfg.paid_max_tokens * output_price) / 1_000_000
            hybrid_budget.reserve(estimated, cfg.paid_budget_usd)
            quota.reserve_paid(self)
        quota.reserve(self)
        payload = {"model": self.model, "messages": [{"role": "system", "content": system},
                                                   {"role": "user", "content": user}],
                   "temperature": self.temperature if temperature is None else temperature,
                    "max_tokens": self.effective_max_tokens,
                    "provider": {"allow_fallbacks": False, "max_price": {"prompt": 0, "completion": 0,
                                                                         "request": 0}}}
        if self.is_paid:
            payload["max_tokens"] = min(self.effective_max_tokens, cfg.paid_max_tokens)
            input_price, output_price = PAID_PRICES[self.participant]
            payload["provider"]["max_price"] = {"prompt": input_price,
                                                 "completion": output_price,
                                                 "request": 0}
        if self.json_mode:
            payload["response_format"] = {"type": "json_object"}
        if (
            not self.is_paid
            and self.reasoning_enabled is not None
            and not self.reasoning_omitted
        ):
            payload["reasoning"] = {"enabled": self.reasoning_enabled}
        _notify_request(payload)
        connection = HTTPSConnection(HOST, timeout=min(cfg.limits.request_timeout_seconds,
                                                       max(0.01, self.deadline - time.monotonic())))
        # A socket timeout alone bounds inactivity, not a slowly streamed response.
        def interrupt():
            sock = getattr(connection, "sock", None)
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        timer = threading.Timer(max(0, self.deadline - time.monotonic()), interrupt)
        timer.start()
        try:
            connection.request("POST", PATH, json.dumps(payload).encode(), {
                "Authorization": "Bearer " + cfg.key, "Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status == 429:
                quota.backoff(response.getheader("Retry-After"))
                retryable = self._recovery_429 < 1
                self._recovery_429 += 1
                raise PublicError(
                    "Quota exhausted",
                    "Quota exhausted: OpenRouter free rate limit reached. Wait before retrying.",
                    "public_quota",
                    diagnostics={"http_status": 429, "retry_after_seconds": response.getheader("Retry-After")},
                    retryable=retryable,
                    )
            if response.status != 200:
                if response.status == 503 and response.getheader("Retry-After"):
                    quota.backoff(response.getheader("Retry-After"))
                raise PublicError("Temporarily unavailable", "OpenRouter free provider request failed.",
                                  _public_http_category(response.status),
                                  diagnostics={"http_status": response.status,
                                               "retry_after_seconds": response.getheader("Retry-After"),
                                               "content_exists": False})
            raw = response.read(1_048_577)
            if len(raw) > 1_048_576:
                raise ValueError("oversize")
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise PublicError("Invalid completion", "Provider returned invalid JSON.",
                                  "invalid_response_json", diagnostics={
                                      "http_status": response.status,
                                      "requested_model": self.model,
                                      "output_character_count": len(raw),
                                      "json_parser_error_type": type(exc).__name__,
                                      "json_parser_error_position": exc.pos,
                                      "ends_with_closing_brace": raw.rstrip().endswith(b"}"),
                                      "content_exists": bool(raw),
                                  }) from None
            if isinstance(data.get("error"), dict):
                raise PublicError("Provider error", "Provider returned an error object; details redacted.",
                                  "provider_error", diagnostics={"content_exists": False,
                                  "provider_error_code": sanitize_visible_text(str(data["error"].get("code", "")))})
            choices = data.get("choices") or []
            if not choices:
                raise PublicError("Invalid completion", "Provider returned no choices.",
                                  "missing_choices", diagnostics={"content_exists": False})
            choice = choices[0]
            finish_reason = choice.get("finish_reason")
            content = choice.get("message", {}).get("content")
            usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
            response_meta = {
                "http_status": response.status,
                "requested_model": self.model,
                "responding_model": data.get("model") if isinstance(data.get("model"), str) else None,
                "finish_reason": finish_reason,
                "output_character_count": len(content) if isinstance(content, str) else 0,
                "completion_tokens": usage.get("completion_tokens"),
                "reasoning_tokens": usage.get("reasoning_tokens"),
                "content_exists": bool(content) if isinstance(content, str) else False,
                "provider_token_exhaustion": finish_reason in ("length", "max_tokens"),
            }
            token_exhausted = finish_reason in ("length", "max_tokens")
            if token_exhausted or not isinstance(content, str) or not content.strip():
                ceiling = self.model_max_tokens.get(self.model, self.max_tokens)
                request_budget = self.effective_max_tokens
                next_budget = min(ceiling, 16384, max(self.effective_max_tokens * 2,
                                                     self.effective_max_tokens + 1))
                can_recover = token_exhausted and self.effective_max_tokens < ceiling
                if can_recover:
                    self.effective_max_tokens = next_budget
                    self.max_tokens = next_budget
                raise PublicError(
                    "Invalid completion", "Provider returned no usable model content.",
                    "token_limit_exhaustion" if token_exhausted else "missing_model_content",
                    diagnostics={
                        **response_meta,
                        "effective_token_budget": request_budget,
                        "next_token_budget": next_budget if token_exhausted else None,
                        "recovery_scheduled": can_recover,
                    },
                    retryable=can_recover,
                )
            if time.monotonic() >= self.deadline:
                raise PublicError("Temporarily unavailable", "Public trial deadline reached.")
            actual = data.get("model")
            if not isinstance(actual, str) or cfg.key in actual or not re.fullmatch(
                    r"[A-Za-z0-9._:/-]{1,160}", actual):
                data.pop("model", None)
            content = content.replace(cfg.key, "[REDACTED]")
            _notify_response(content, data)
            return content
        except (socket.timeout, TimeoutError):
            raise PublicError("Timed out", "Provider request timed out.", "request_timeout",
                              diagnostics={"content_exists": False}) from None
        except (OSError, HTTPException):
            raise PublicError("Network failure", "Could not connect to the provider.",
                              "network_connection_failure",
                              diagnostics={"content_exists": False}) from None
        except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError):
            raise PublicError("Invalid completion", "Provider returned invalid JSON or completion data.",
                              "invalid_response_json",
                              diagnostics={"content_exists": False}) from None
        finally:
            timer.cancel()
            connection.close()


class PublicRoutedClient(RoutedClient):
    """Role-routed public client bound to the one shared free-trial lease.

    Every participant client and the reviewer client created for this run share
    a single ``PublicTrial``: one lease, one call budget, one deadline, one
    request window and one cooldown for the whole seven-plus-one trial.
    """

    def __init__(self, assignment, clients, *, reviewer_client=None,
                 reviewer_model=None, identity_source="provider_reported",
                 enforce_model_identity=True):
        super().__init__(
            assignment, clients, reviewer_client=reviewer_client,
            reviewer_model=reviewer_model, identity_source=identity_source,
            enforce_model_identity=enforce_model_identity,
        )
        sample = list(clients.values())
        if reviewer_client is not None:
            sample.append(reviewer_client)
        trial_objs = [getattr(c, "trial", None) for c in sample]
        if any(t is None for t in trial_objs) or len({id(t) for t in trial_objs}) != 1:
            raise PublicError(
                "Configuration required",
                "All public participants and the reviewer must share one trial lease.",
            )
        self.trial = trial_objs[0]
        self.model_selection = "fixed_free"

    @property
    def used(self) -> int:
        return self.trial.used

    @property
    def deadline(self) -> float:
        return self.trial.deadline

    @property
    def settings(self) -> Settings:
        return self.trial.settings

    def quota_report(self) -> dict:
        return _quota_report(self.trial)
