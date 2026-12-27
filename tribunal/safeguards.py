"""Execution safeguards for model calls.

These controls live on the server/runtime side, never in browser-supplied state:
bounded retries, a hard model-call budget per trial, mandatory confirmation for
live web execution, and explicit provider selection for batch scripts.
"""
from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Optional

from .llm import LLMError

MIN_STANDARD_MODEL_CALLS = 7
MIN_ENHANCED_MODEL_CALLS = 14
MAX_BOUNDED_RETRIES = 5
DEFAULT_MAX_RETRIES = 2
DEFAULT_MAX_MODEL_CALLS = 60
MAX_MODEL_CALLS_HARD_CAP = 500
DEFAULT_MAX_TRIAL_SECONDS = 900
DEFAULT_RATE_LIMIT_PER_MINUTE = 3
DEFAULT_MAX_CONCURRENT_TRIALS = 1
DEFAULT_REQUEST_TIMEOUT = 180


class LiveExecutionDisabled(LLMError):
    """Live execution is disabled by default unless explicitly enabled server-side."""

    def __init__(self):
        super().__init__(
            "Live provider execution is disabled on this deployment by default. "
            "An authorized operator must enable it server-side; no provider request was made.",
            category="live_execution_disabled",
            retryable=False,
        )


class LiveExecutionNotAuthorized(LLMError):
    """The session/operator is not on the server-side authorized operator allow-list."""

    def __init__(self, message: Optional[str] = None):
        super().__init__(
            message or (
                "Live execution is not authorized for this session. An authenticated operator "
                "on the server-side allow-list is required; no provider request was made."
            ),
            category="live_not_authorized",
            retryable=False,
        )


class RateLimitExceeded(LLMError):
    def __init__(self, max_requests: int, window_seconds: float):
        super().__init__(
            f"Server-side live execution rate limit reached ({max_requests} per "
            f"{int(window_seconds)} seconds). No provider request was made.",
            category="rate_limit_exceeded",
            retryable=False,
        )


class ConcurrencyLimitExceeded(LLMError):
    def __init__(self, limit: int):
        super().__init__(
            f"Server-side concurrent live trial limit reached ({limit}). "
            "No provider request was made.",
            category="concurrency_limit_exceeded",
            retryable=False,
        )


def _truthy_flag(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def _policy_value(key: str, env, secrets):
    """Env first, then Streamlit Secrets; no values are logged or persisted."""
    if env is not None:
        value = env.get(key)
        if value not in (None, ""):
            return value
    if secrets is not None:
        value = secrets.get(key)
        if value not in (None, ""):
            return value
    return None


def _allowed_operators(value) -> tuple:
    if value is None:
        return ()
    if isinstance(value, str):
        items = value.replace(";", ",").split(",")
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        items = [value]
    return tuple(
        str(item).strip().lower() for item in items
        if str(item).strip()
    )


def live_policy_status(*, env=None, secrets=None, operator: Optional[str] = None) -> dict:
    """Describe the public live-execution policy without exposing credentials."""
    env_map = os.environ if env is None else env
    enabled = _truthy_flag(_policy_value("TRIBUNAL_LIVE_ENABLED", env_map, secrets))
    allowed = _allowed_operators(
        _policy_value("TRIBUNAL_ALLOWED_OPERATORS", env_map, secrets)
    )
    operator_norm = str(operator or "").strip().lower()
    authorized = bool(enabled and allowed and operator_norm and operator_norm in allowed)
    return {
        "live_enabled": enabled,
        "operator_configured": bool(operator_norm),
        "allow_list_configured": bool(allowed),
        "authorized": authorized,
    }


def assert_live_execution_allowed(operator: Optional[str], *, env=None,
                                  secrets=None) -> bool:
    """Server-side gate for live execution.

    Live execution is disabled by default. Even when explicitly enabled, an
    authenticated operator must match the server-side allow-list. This gate never
    stores or logs credentials or operator identifiers.
    """
    env_map = os.environ if env is None else env
    enabled = _truthy_flag(_policy_value("TRIBUNAL_LIVE_ENABLED", env_map, secrets))
    if not enabled:
        raise LiveExecutionDisabled()
    allowed = _allowed_operators(
        _policy_value("TRIBUNAL_ALLOWED_OPERATORS", env_map, secrets)
    )
    if not allowed:
        raise LiveExecutionNotAuthorized(
            "Live execution requires a server-side authorized operator allow-list "
            "(TRIBUNAL_ALLOWED_OPERATORS). No provider request was made."
        )
    operator_norm = str(operator or "").strip().lower()
    if not operator_norm or operator_norm not in allowed:
        raise LiveExecutionNotAuthorized()
    return True


class LiveRateLimiter:
    """In-process sliding-window rate limiter for live trial starts.

    Limitation: state is per process and per worker, so it is not a distributed
    shared-spending control across multiple server instances or restarts.
    """

    def __init__(self, max_requests: int = DEFAULT_RATE_LIMIT_PER_MINUTE,
                 window_seconds: float = 60.0, clock=None):
        if isinstance(max_requests, bool) or not isinstance(max_requests, int) or max_requests < 1:
            raise ValueError("max_requests must be a positive integer.")
        if not isinstance(window_seconds, (int, float)) or window_seconds <= 0:
            raise ValueError("window_seconds must be positive.")
        self.max_requests = max_requests
        self.window_seconds = float(window_seconds)
        self._clock = clock or time.monotonic
        self._events = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str = "global") -> bool:
        bucket_key = str(key or "global")
        now = self._clock()
        with self._lock:
            bucket = self._events[bucket_key]
            cutoff = now - self.window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise RateLimitExceeded(self.max_requests, self.window_seconds)
            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


class ConcurrencyLimiter:
    """In-process bound on simultaneous live trials (not cross-worker)."""

    def __init__(self, max_concurrent: int = DEFAULT_MAX_CONCURRENT_TRIALS):
        if isinstance(max_concurrent, bool) or not isinstance(max_concurrent, int) \
                or max_concurrent < 1:
            raise ValueError("max_concurrent must be a positive integer.")
        self.max_concurrent = max_concurrent
        self._active = 0
        self._lock = threading.Lock()

    @property
    def active(self) -> int:
        with self._lock:
            return self._active

    @contextmanager
    def acquire(self, key: str = "global"):
        with self._lock:
            if self._active >= self.max_concurrent:
                raise ConcurrencyLimitExceeded(self.max_concurrent)
            self._active += 1
        try:
            yield True
        finally:
            with self._lock:
                self._active = max(0, self._active - 1)


LIVE_RATE_LIMITER = LiveRateLimiter()
LIVE_CONCURRENCY_LIMITER = ConcurrencyLimiter()

_RATE_LIMITERS = {DEFAULT_RATE_LIMIT_PER_MINUTE: LIVE_RATE_LIMITER}
_CONCURRENCY_LIMITERS = {DEFAULT_MAX_CONCURRENT_TRIALS: LIVE_CONCURRENCY_LIMITER}
_LIMITER_LOCK = threading.Lock()


def get_live_rate_limiter(max_requests: int = DEFAULT_RATE_LIMIT_PER_MINUTE) -> LiveRateLimiter:
    """Return a process-local limiter for the configured per-minute cap.

    In-memory only: limits are per process/worker, not shared across replicas.
    """
    key = _bounded_int(max_requests, "rate_limit_per_minute", 1, 60)
    with _LIMITER_LOCK:
        limiter = _RATE_LIMITERS.get(key)
        if limiter is None:
            limiter = LiveRateLimiter(max_requests=key)
            _RATE_LIMITERS[key] = limiter
        return limiter


def get_concurrency_limiter(max_concurrent: int = DEFAULT_MAX_CONCURRENT_TRIALS) -> ConcurrencyLimiter:
    """Return a process-local concurrency limiter for the configured cap."""
    key = _bounded_int(max_concurrent, "max_concurrent_trials", 1, 8)
    with _LIMITER_LOCK:
        limiter = _CONCURRENCY_LIMITERS.get(key)
        if limiter is None:
            limiter = ConcurrencyLimiter(max_concurrent=key)
            _CONCURRENCY_LIMITERS[key] = limiter
        return limiter


class CallLimitExceeded(LLMError):
    """Raised when a trial exhausts its server-side model-call budget."""

    def __init__(self, limit: int):
        super().__init__(
            f"Server-side model call limit reached ({limit} calls). "
            "The trial stopped before making another provider request.",
            category="call_limit_exceeded",
            retryable=False,
        )
        self.limit = limit


class LiveExecutionNotConfirmed(LLMError):
    """Raised when live execution is requested without explicit confirmation."""

    def __init__(self):
        super().__init__(
            "Live execution requires an explicit confirmation. No provider request was made.",
            category="live_confirmation_required",
            retryable=False,
        )


def assert_live_confirmation(confirmed: bool) -> bool:
    if confirmed is not True:
        raise LiveExecutionNotConfirmed()
    return True


def _bounded_int(value, name: str, minimum: int, maximum: Optional[int] = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer.")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}.")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be <= {maximum}.")
    return value


@dataclass(frozen=True)
class ExecutionLimits:
    """Server-side limits applied to a Tribunal execution."""

    max_model_calls: int = DEFAULT_MAX_MODEL_CALLS
    max_retries: int = DEFAULT_MAX_RETRIES
    max_trial_seconds: int = DEFAULT_MAX_TRIAL_SECONDS
    rate_limit_per_minute: int = DEFAULT_RATE_LIMIT_PER_MINUTE
    max_concurrent_trials: int = DEFAULT_MAX_CONCURRENT_TRIALS
    request_timeout_seconds: int = DEFAULT_REQUEST_TIMEOUT

    def __post_init__(self) -> None:
        _bounded_int(self.max_model_calls, "max_model_calls", 1,
                     MAX_MODEL_CALLS_HARD_CAP)
        _bounded_int(self.max_retries, "max_retries", 0, MAX_BOUNDED_RETRIES)
        _bounded_int(self.max_trial_seconds, "max_trial_seconds", 1, 7200)
        _bounded_int(self.rate_limit_per_minute, "rate_limit_per_minute", 1, 60)
        _bounded_int(self.max_concurrent_trials, "max_concurrent_trials", 1, 8)
        _bounded_int(self.request_timeout_seconds, "request_timeout_seconds", 1, 600)

    @classmethod
    def from_env(cls, *, env=None, secrets=None) -> "ExecutionLimits":
        """Resolve limits with explicit env > Streamlit Secrets > defaults.

        Parsed values are validated by ``__post_init__`` and never include secrets.
        """
        env_map = os.environ if env is None else env
        sec = secrets if isinstance(secrets, dict) else {}

        def read_int(name: str, default: int) -> int:
            raw = _policy_value(name, env_map, sec)
            if raw in (None, ""):
                return default
            try:
                return int(raw)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{name} must be an integer.") from exc

        max_calls = read_int("TRIBUNAL_MAX_MODEL_CALLS", DEFAULT_MAX_MODEL_CALLS)
        max_retries = read_int("TRIBUNAL_MAX_RETRIES", DEFAULT_MAX_RETRIES)
        max_trial_seconds = read_int("TRIBUNAL_MAX_TRIAL_SECONDS", DEFAULT_MAX_TRIAL_SECONDS)
        rate_limit = read_int("TRIBUNAL_RATE_LIMIT_PER_MINUTE", DEFAULT_RATE_LIMIT_PER_MINUTE)
        max_concurrent = read_int("TRIBUNAL_MAX_CONCURRENT_TRIALS",
                                  DEFAULT_MAX_CONCURRENT_TRIALS)
        request_timeout = read_int("TRIBUNAL_REQUEST_TIMEOUT", DEFAULT_REQUEST_TIMEOUT)
        # Validate integer values with explicit categories.
        for name, value, minimum, maximum in (
            ("TRIBUNAL_MAX_MODEL_CALLS", max_calls, 1, MAX_MODEL_CALLS_HARD_CAP),
            ("TRIBUNAL_MAX_RETRIES", max_retries, 0, MAX_BOUNDED_RETRIES),
            ("TRIBUNAL_MAX_TRIAL_SECONDS", max_trial_seconds, 1, 7200),
            ("TRIBUNAL_RATE_LIMIT_PER_MINUTE", rate_limit, 1, 60),
            ("TRIBUNAL_MAX_CONCURRENT_TRIALS", max_concurrent, 1, 8),
            ("TRIBUNAL_REQUEST_TIMEOUT", request_timeout, 1, 600),
        ):
            if value < minimum:
                raise ValueError(f"{name} must be >= {minimum}.")
            if value > maximum:
                raise ValueError(f"{name} must be <= {maximum}.")
        return cls(
            max_model_calls=max_calls,
            max_retries=max_retries,
            max_trial_seconds=max_trial_seconds,
            rate_limit_per_minute=rate_limit,
            max_concurrent_trials=max_concurrent,
            request_timeout_seconds=request_timeout,
        )

    def snapshot(self) -> dict:
        return {
            "max_model_calls": self.max_model_calls,
            "max_retries": self.max_retries,
            "max_trial_seconds": self.max_trial_seconds,
            "rate_limit_per_minute": self.rate_limit_per_minute,
            "max_concurrent_trials": self.max_concurrent_trials,
            "request_timeout_seconds": self.request_timeout_seconds,
            "min_standard_model_calls": MIN_STANDARD_MODEL_CALLS,
            "max_bounded_retries": MAX_BOUNDED_RETRIES,
        }


class CallBudget:
    """Thread-safe reservation counter for one trial's model calls."""

    def __init__(self, max_calls: int):
        self.max_calls = _bounded_int(max_calls, "max_calls", 1, MAX_MODEL_CALLS_HARD_CAP)
        self._lock = threading.Lock()
        self._used = 0

    @property
    def used(self) -> int:
        with self._lock:
            return self._used

    @property
    def remaining(self) -> int:
        with self._lock:
            return max(0, self.max_calls - self._used)

    def reserve(self) -> int:
        with self._lock:
            if self._used >= self.max_calls:
                raise CallLimitExceeded(self.max_calls)
            self._used += 1
            return self._used
