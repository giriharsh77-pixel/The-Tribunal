"""Server-only OpenRouter free lane. No generic provider resolution or HTTP redirects."""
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

from .llm import LLMError, _notify_request, _notify_response, config_lookup, sanitize_visible_text
from .safeguards import ExecutionLimits, MIN_STANDARD_MODEL_CALLS


HOST = "openrouter.ai"
PATH = "/api/v1/chat/completions"
ROOT = "https://openrouter.ai/api/v1"
FREE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*:free")


def free_model(model):
    return model == "openrouter/free" or bool(FREE_ID.fullmatch(model))


class PublicError(LLMError):
    def __init__(self, status, message, category="public_unavailable"):
        super().__init__(message, category=category, retryable=False)
        self.readiness = status


@dataclass(frozen=True)
class Settings:
    model: str
    key: str = field(repr=False)
    limits: ExecutionLimits
    cooldown: int

    @classmethod
    def load(cls, secrets, env=None):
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
        model = get("TRIBUNAL_PUBLIC_FREE_MODEL", "openrouter/free")
        if not key or key.startswith("replace-"):
            raise PublicError("Configuration required", "Configure the server's OpenRouter key.")
        if not free_model(model) or sanitize_visible_text(model) != model or key in model:
            raise PublicError("Configuration required", "Select openrouter/free or a fixed vendor/model:free.")
        if get("TRIBUNAL_BASE_URL", ROOT).rstrip("/") != ROOT:
            raise PublicError("Configuration required", "Remove the conflicting endpoint override.")
        limits = ExecutionLimits(max_model_calls=number("MAX_CALLS", 24, MIN_STANDARD_MODEL_CALLS, 60),
                                 max_retries=number("MAX_RETRIES", 2, 0, 5),
                                 request_timeout_seconds=60, max_trial_seconds=300,
                                 max_concurrent_trials=1)
        return cls(model, key, limits, number("COOLDOWN_SECONDS", 300, 1, 86400))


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
            raise PublicError("Quota exhausted", "Request quota paused. Wait for the request window "
                              "or provider backoff to expire before starting again.", "public_quota")

    def check_start(self, cooldown_until):
        if self.active is not None:
            raise PublicError("Trial already running", "Wait for the active public trial to finish.")
        now = time.monotonic()
        self.check_window(now)
        if now < cooldown_until:
            raise PublicError("Temporarily unavailable", "Session cooldown active. Try again later.")

    def reserve(self, client):
        with self.lock:
            now = time.monotonic()
            if self.active is not client or now >= client.deadline:
                raise PublicError("Temporarily unavailable", "Public trial expired or is inactive.")
            self.check_window(now)
            if client.used >= client.settings.limits.max_model_calls:
                raise PublicError("Quota exhausted", "Trial call budget exhausted.", "call_limit_exceeded")
            self.requests.append(now)
            client.used += 1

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


quota = PublicQuota()


def readiness(secrets, *, confirmed, cooldown_until=0, env=None):
    try:
        cfg = Settings.load(secrets, env)
        with quota.lock:
            quota.check_start(cooldown_until)
        if confirmed is not True:
            return "Confirmation required", "Confirm this trial to use public requests."
        return "Ready", f"{cfg.model}: free capacity is not guaranteed."
    except PublicError as exc:
        return exc.readiness, str(exc)


@contextmanager
def public_trial(secrets, *, confirmed, cooldown_until):
    cfg = Settings.load(secrets)
    if confirmed is not True:
        raise PublicError("Confirmation required", "Confirm the public trial first.")
    client = PublicClient(cfg)
    with quota.lock:
        quota.check_start(cooldown_until)
        quota.active = client
    try:
        yield client
    finally:
        with quota.lock:
            quota.active = None


class PublicClient:
    provider = "openrouter"
    execution_mode = "live"
    temperature = 0.7
    max_tokens = 4096

    def __init__(self, settings):
        self.settings = settings
        self.model = settings.model
        self.used = 0
        self.deadline = time.monotonic() + settings.limits.max_trial_seconds
        self.model_selection = "free_router" if self.model == "openrouter/free" else "fixed_free"

    def complete(self, system, user, temperature=None):
        cfg = self.settings
        if self.model != cfg.model or not free_model(cfg.model):
            raise PublicError("Configuration required", "Unapproved model at request boundary.")
        quota.reserve(self)
        payload = {"model": cfg.model, "messages": [{"role": "system", "content": system},
                                                   {"role": "user", "content": user}],
                   "temperature": self.temperature if temperature is None else temperature,
                   "max_tokens": self.max_tokens,
                   "provider": {"allow_fallbacks": False, "max_price": {"prompt": 0, "completion": 0,
                                                                        "request": 0}}}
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
                raise PublicError("Quota exhausted", "OpenRouter quota exhausted. Wait before retrying.",
                                  "public_quota")
            if response.status != 200:
                if response.status == 503 and response.getheader("Retry-After"):
                    quota.backoff(response.getheader("Retry-After"))
                raise PublicError("Temporarily unavailable", "OpenRouter free capacity unavailable.")
            raw = response.read(1_048_577)
            if len(raw) > 1_048_576:
                raise ValueError("oversize")
            data = json.loads(raw)
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("empty")
            if time.monotonic() >= self.deadline:
                raise PublicError("Temporarily unavailable", "Public trial deadline reached.")
            actual = data.get("model")
            if not isinstance(actual, str) or cfg.key in actual or not re.fullmatch(
                    r"[A-Za-z0-9._:/-]{1,160}", actual):
                data.pop("model", None)
            content = content.replace(cfg.key, "[REDACTED]")
            _notify_response(content, data)
            return content
        except (OSError, HTTPException, KeyError, IndexError, TypeError, ValueError):
            raise PublicError("Temporarily unavailable", "Invalid, empty or unavailable free completion.") from None
        finally:
            timer.cancel()
            connection.close()
