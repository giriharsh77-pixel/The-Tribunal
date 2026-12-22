"""Execution safeguards for model calls.

These controls live on the server/runtime side, never in browser-supplied state:
bounded retries, a hard model-call budget per trial, mandatory confirmation for
live web execution, and explicit provider selection for batch scripts.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from typing import Optional

from .llm import LLMError

MIN_STANDARD_MODEL_CALLS = 14
MAX_BOUNDED_RETRIES = 5
DEFAULT_MAX_RETRIES = 2
DEFAULT_MAX_MODEL_CALLS = 60
MAX_MODEL_CALLS_HARD_CAP = 500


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

    def __post_init__(self) -> None:
        _bounded_int(self.max_model_calls, "max_model_calls", 1,
                     MAX_MODEL_CALLS_HARD_CAP)
        _bounded_int(self.max_retries, "max_retries", 0, MAX_BOUNDED_RETRIES)

    @classmethod
    def from_env(cls) -> "ExecutionLimits":
        raw_calls = os.environ.get("TRIBUNAL_MAX_MODEL_CALLS")
        raw_retries = os.environ.get("TRIBUNAL_MAX_RETRIES")
        try:
            max_calls = int(raw_calls) if raw_calls not in (None, "") else DEFAULT_MAX_MODEL_CALLS
            max_retries = int(raw_retries) if raw_retries not in (None, "") else DEFAULT_MAX_RETRIES
        except ValueError as exc:
            raise ValueError(
                "TRIBUNAL_MAX_MODEL_CALLS and TRIBUNAL_MAX_RETRIES must be integers."
            ) from exc
        return cls(max_model_calls=max_calls, max_retries=max_retries)

    def snapshot(self) -> dict:
        return {
            "max_model_calls": self.max_model_calls,
            "max_retries": self.max_retries,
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
