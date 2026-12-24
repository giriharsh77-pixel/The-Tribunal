"""LLM backends.

* OpenAICompatClient: any OpenAI-compatible /chat/completions endpoint. This covers OpenCode
  Zen / OpenRouter / Gemini's OpenAI-compatible endpoint / vLLM on your HPC / Ollama.
  You only change base_url, api_key and model.
* MockClient: deterministic fake model so the pipeline can run without network or cost.

Standard library only (urllib), so there is nothing to install.
"""
from __future__ import annotations

import contextvars
import hashlib
import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlsplit

from .facts import FACTS, OPEN_QUESTIONS
from .profiles import JUDGES


_ACTIVE_ROUTE: contextvars.ContextVar[Optional[Tuple[str, str]]] = contextvars.ContextVar(
    "tribunal_active_route", default=None
)
_ACTIVE_OBSERVER: contextvars.ContextVar[object] = contextvars.ContextVar(
    "tribunal_call_observer", default=None
)


@contextmanager
def _routed(route: Optional[Tuple[str, str]]):
    token = _ACTIVE_ROUTE.set(route)
    try:
        yield
    finally:
        _ACTIVE_ROUTE.reset(token)


@contextmanager
def _observed(observer):
    token = _ACTIVE_OBSERVER.set(observer)
    try:
        yield
    finally:
        _ACTIVE_OBSERVER.reset(token)


def _notify_request(payload: dict) -> None:
    observer = _ACTIVE_OBSERVER.get()
    if observer is not None and hasattr(observer, "on_request"):
        observer.on_request(payload)


def _notify_response(content: str, data: dict) -> None:
    observer = _ACTIVE_OBSERVER.get()
    if observer is not None and hasattr(observer, "on_response"):
        observer.on_response(content, _normalize_usage(data.get("usage")))
        model = data.get("model")
        if isinstance(model, str) and re.fullmatch(r"[A-Za-z0-9._:/-]{1,160}", model):
            observer.responding_model = sanitize_visible_text(model)


def invoke_client(client, route: Optional[Tuple[str, str]], system: str, user: str,
                  temperature: Optional[float] = None, observer=None) -> str:
    """Call a provider while keeping mock routing metadata out of model-visible text."""
    with _routed(route), _observed(observer):
        return client.complete(system, user, temperature)


def _infer_mock_route(system: str, user: str) -> Optional[Tuple[str, str]]:
    """Fallback route inference for direct mock calls in scripts/tests.

    Normal pipeline calls supply the route explicitly through ``invoke_client`` so
    routing metadata never appears in a model-visible message.
    """
    legacy = re.search(r"\[ROLE:(advocate|judge|grader):([a-z_]+)\]", system)
    if legacy:
        return legacy.group(1), legacy.group(2)
    if "Review a single draft" in system:
        return "grader", "pack"
    if "strict, literal grader" in system or "RUBRIC ITEMS" in user:
        return "grader", "persona"
    if "You audit one agent's output" in system:
        return "grader", "facts"
    if '"verdict"' in system or "was Jon justified in killing Daenerys" in system:
        if "Judge A" in system or "Kant" in system:
            return "judge", "kant"
        if "Judge B" in system or "Mill" in system:
            return "judge", "mill"
        if "Judge C" in system or "Arendt" in system:
            return "judge", "arendt"
        return "judge", "bare"
    for name, key in (("Jon Snow", "jon"), ("Tyrion Lannister", "tyrion"),
                      ("Daenerys Targaryen", "daenerys"), ("Grey Worm", "grey_worm")):
        if f"You are {name}" in system:
            return "advocate", key
    return None


DEFAULT_LIVE_PROVIDER = "gemini"

PROVIDER_REGISTRY = {
    "gemini": {
        "label": "Google Gemini",
        "execution_mode": "live",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "api_key_vars": ("GEMINI_API_KEY",),
        "model_vars": ("GEMINI_MODEL",),
        "key_required": True,
        "supported_parameters": ("temperature", "max_tokens", "reasoning_effort", "timeout"),
    },
    "openrouter": {
        "label": "OpenRouter",
        "execution_mode": "live",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_vars": ("OPENROUTER_API_KEY",),
        "model_vars": ("OPENROUTER_MODEL",),
        "key_required": True,
        "supported_parameters": ("temperature", "max_tokens", "timeout"),
    },
    "openai": {
        "label": "OpenAI-compatible endpoint",
        "execution_mode": "live",
        "base_url": "",
        "base_url_vars": ("TRIBUNAL_BASE_URL",),
        "api_key_vars": ("TRIBUNAL_API_KEY",),
        "model_vars": ("TRIBUNAL_MODEL",),
        "key_required": False,
        "supported_parameters": (
            "temperature", "max_tokens", "reasoning_effort", "timeout", "base_url",
        ),
    },
}

LIVE_PROVIDERS = tuple(PROVIDER_REGISTRY)
_PROVIDER_ALIASES = {
    "google": "gemini",
    "google_gemini": "gemini",
    "openai_compatible": "openai",
    "openai-compatible": "openai",
    "generic": "openai",
    "compatible": "openai",
    "openrouter.ai": "openrouter",
    "mock": "mock",
    "offline": "mock",
}


def normalize_provider(name: str) -> str:
    """Normalize a user/server-supplied provider name without leaking values."""
    raw = str(name or "").strip().lower()
    if not raw:
        return DEFAULT_LIVE_PROVIDER
    return _PROVIDER_ALIASES.get(raw, raw)


def _mapping_lookup(key: str, env, secrets) -> str:
    """Lookup precedence for one key: environment then Streamlit Secrets."""
    if env is not None:
        value = env.get(key)
        if value not in (None, ""):
            return str(value)
    if secrets is not None:
        value = secrets.get(key)
        if value not in (None, ""):
            return str(value)
    return ""


def resolve_provider_name(explicit: Optional[str] = None, *, env=None,
                          secrets=None) -> str:
    env_map = os.environ if env is None else env
    if explicit not in (None, ""):
        name = str(explicit)
    else:
        configured = _mapping_lookup("TRIBUNAL_PROVIDER", env_map, secrets)
        if configured:
            name = configured
        else:
            # Gemini remains the default live provider. Preserve legacy generic
            # deployments that only configure TRIBUNAL_BASE_URL / TRIBUNAL_MODEL /
            # TRIBUNAL_API_KEY without any Gemini settings; never auto-switch to
            # OpenRouter or another paid provider.
            has_gemini = bool(
                _mapping_lookup("GEMINI_API_KEY", env_map, secrets)
                or _mapping_lookup("GEMINI_MODEL", env_map, secrets)
            )
            has_legacy = bool(
                _mapping_lookup("TRIBUNAL_BASE_URL", env_map, secrets)
                or _mapping_lookup("TRIBUNAL_MODEL", env_map, secrets)
            )
            name = "openai" if has_legacy and not has_gemini else DEFAULT_LIVE_PROVIDER
    normalized = normalize_provider(name)
    if normalized != "mock" and normalized not in PROVIDER_REGISTRY:
        raise LLMError(
            "Unknown provider selection. Supported providers: "
            + ", ".join(list(LIVE_PROVIDERS) + ["mock"])
            + ".",
            category="configuration_error",
            retryable=False,
        )
    return normalized


def config_lookup(key: str, *, env=None, secrets=None) -> str:
    """Resolve a non-secret configuration value (env then Streamlit Secrets)."""
    env_map = os.environ if env is None else env
    return _mapping_lookup(key, env_map, secrets)


class LLMError(RuntimeError):
    """Provider/configuration error with a sanitized category for audit records."""

    def __init__(self, message: str, *, category: str = "provider_error",
                 retryable: bool = True, status: Optional[int] = None,
                 diagnostics: Optional[dict] = None):
        super().__init__(message)
        self.category = category
        self.retryable = retryable
        self.status = status
        self.diagnostics = sanitize_value(diagnostics) if isinstance(diagnostics, dict) else {}


_SECRET_KEY_RE = re.compile(r"\bsk-[A-Za-z0-9_-]{4,}\b")
_GOOGLE_KEY_RE = re.compile(r"\bAIza[0-9A-Za-z_-]{10,}\b")
_BEARER_RE = re.compile(r"(?i)\bbearer\s+[^\s\"']+")
_CREDENTIAL_RE = re.compile(
    r"(?i)\b(authorization|api[_-]?key|access[_-]?token|token|secret|password)\s*[:=]\s*[^\s\"']+"
)
_HIDDEN_REASONING_KEYS = {
    "reasoning_content", "reasoning", "chain_of_thought", "hidden_reasoning",
    "internal_reasoning", "internal_monologue", "thinking", "thoughts",
}


def _http_failure_category(status: int) -> str:
    return {
        400: "invalid_request",
        401: "authentication_failure",
        402: "insufficient_credits",
        403: "provider_policy_rejection",
        404: "invalid_model_identifier",
        408: "request_timeout",
        409: "provider_capacity_unavailable",
        429: "rate_limit",
    }.get(status, "http_server_error" if status >= 500 else "provider_error")


def sanitize_visible_text(text: str, limit: Optional[int] = None) -> str:
    """Redact credential-like fragments without changing normal prompt formatting."""
    value = str(text)
    value = _SECRET_KEY_RE.sub("[redacted-key]", value)
    value = _GOOGLE_KEY_RE.sub("[redacted-key]", value)
    value = _BEARER_RE.sub("Bearer [redacted]", value)
    value = _CREDENTIAL_RE.sub(lambda m: f"{m.group(1)}=[redacted]", value)
    if limit is not None and len(value) > limit:
        return value[:limit]
    return value


def sanitize_value(value):
    """Recursively sanitize values before persistence and drop hidden reasoning keys."""
    if isinstance(value, str):
        return sanitize_visible_text(value)
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if str(key).strip().lower() in _HIDDEN_REASONING_KEYS:
                continue
            out[sanitize_visible_text(str(key))] = sanitize_value(item)
        return out
    if isinstance(value, (list, tuple)):
        return [sanitize_value(item) for item in value]
    return value


def _normalize_usage(usage) -> Optional[dict]:
    """Return only provider-reported public token counts; never infer missing totals."""
    if not isinstance(usage, dict):
        return None
    def _int(value):
        return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
    inp = _int(usage.get("prompt_tokens", usage.get("input_tokens")))
    out = _int(usage.get("completion_tokens", usage.get("output_tokens")))
    total = _int(usage.get("total_tokens"))
    if inp is None and out is None and total is None:
        return None
    return {"input_tokens": inp, "output_tokens": out, "total_tokens": total}


def sanitize_error_text(text: str, limit: int = 400) -> str:
    """Remove credential-like fragments and provider response bodies from text."""
    value = str(text)
    value = _SECRET_KEY_RE.sub("[redacted-key]", value)
    value = _GOOGLE_KEY_RE.sub("[redacted-key]", value)
    value = _BEARER_RE.sub("Bearer [redacted]", value)
    value = _CREDENTIAL_RE.sub(lambda m: f"{m.group(1)}=[redacted]", value)
    value = " ".join(value.split())
    if len(value) > limit:
        return value[:limit] + "..."
    return value


def _safe_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        if not parts.scheme:
            return parts.path or "[unset]"
        host = parts.hostname or ""
        if parts.port:
            host += f":{parts.port}"
        return f"{parts.scheme}://{host}{parts.path}"
    except ValueError:
        return "[invalid-url]"


def _positive_int(value, name: str, default: int) -> int:
    if value in (None, ""):
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise LLMError(
            f"{name} must be a positive integer.",
            category="configuration_error", retryable=False,
        ) from exc
    if isinstance(value, bool) or parsed < 1:
        raise LLMError(
            f"{name} must be a positive integer.",
            category="configuration_error", retryable=False,
        )
    return parsed


@dataclass
class LLMConfig:
    base_url: str = ""
    api_key: str = field(default="", repr=False)
    model: str = ""
    temperature: float = 0.7
    max_tokens: int = 1800
    reasoning_effort: str = ""
    timeout: int = 180
    max_http_retries: int = 4
    provider: str = "openai"

    def snapshot(self) -> dict:
        """Sanitized effective configuration safe to persist in audit metadata."""
        return {
            "provider": self.provider,
            "execution_mode": "live",
            "base_url": _safe_url(self.base_url),
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "reasoning_effort": self.reasoning_effort,
            "timeout": self.timeout,
            "max_http_retries": self.max_http_retries,
        }

    @classmethod
    def from_env(cls, *, secrets=None, provider: Optional[str] = None, **overrides) -> "LLMConfig":
        """Resolve provider configuration.

        Precedence: explicit call overrides > process environment > Streamlit Secrets
        mapping. Legacy TRIBUNAL_* keys remain supported for the generic provider.
        Provider credentials are read only from the selected provider's key variable;
        credentials are never shared across providers. This method does not read `.env`;
        the CLI loads `.env` into the environment explicitly when invoked.
        """
        env = os.environ
        sec = secrets if isinstance(secrets, dict) else (
            dict(secrets) if secrets is not None else {}
        )
        allowed_overrides = {
            "base_url", "api_key", "model", "temperature", "max_tokens",
            "reasoning_effort", "timeout", "max_http_retries",
        }
        unknown = sorted(set(overrides) - allowed_overrides)
        if unknown:
            raise LLMError(
                "Unsupported configuration parameter(s): " + ", ".join(unknown) + ".",
                category="configuration_error", retryable=False,
            )
        resolved_provider = resolve_provider_name(provider, env=env, secrets=sec)
        if resolved_provider == "mock":
            raise LLMError(
                "The mock provider does not use live LLM configuration.",
                category="configuration_error", retryable=False,
            )
        spec = PROVIDER_REGISTRY[resolved_provider]

        def override(name, default=None):
            value = overrides.get(name)
            return default if value is None else value

        def lookup(keys):
            for key in keys:
                value = _mapping_lookup(key, env, sec)
                if value:
                    return value
            return ""

        # Fixed endpoints for managed providers: environment variables and call
        # options cannot redirect provider credentials to another host.
        if resolved_provider in ("gemini", "openrouter"):
            base_url = spec["base_url"]
            explicit_base = override("base_url")
            if explicit_base not in (None, "") and (
                str(explicit_base).strip().rstrip("/") != base_url.rstrip("/")
            ):
                raise LLMError(
                    f"Custom base_url is not supported for provider '{resolved_provider}'; "
                    "use TRIBUNAL_PROVIDER=openai for a generic compatible endpoint.",
                    category="configuration_error", retryable=False,
                )
        else:
            base_url = override("base_url")
            if base_url is None:
                base_url = lookup(spec.get("base_url_vars", ()))

        api_key = override("api_key")
        if api_key is None:
            api_key = lookup(spec.get("api_key_vars", ()))
        model = override("model")
        if model is None:
            model = lookup(spec.get("model_vars", ()))

        raw_max_tokens = overrides.get("max_tokens")
        if raw_max_tokens is None:
            raw_max_tokens = _mapping_lookup("TRIBUNAL_MAX_TOKENS", env, sec)
        max_tokens = _positive_int(raw_max_tokens, "TRIBUNAL_MAX_TOKENS", 1800)

        raw_timeout = overrides.get("timeout")
        if raw_timeout is None:
            raw_timeout = (_mapping_lookup("TRIBUNAL_REQUEST_TIMEOUT", env, sec)
                           or _mapping_lookup("TRIBUNAL_TIMEOUT_SECONDS", env, sec))
        timeout = _positive_int(raw_timeout, "TRIBUNAL_REQUEST_TIMEOUT", 180)

        raw_retries = overrides.get("max_http_retries")
        if raw_retries is None:
            raw_retries = _mapping_lookup("TRIBUNAL_MAX_HTTP_RETRIES", env, sec)
        max_http_retries = _positive_int(raw_retries, "TRIBUNAL_MAX_HTTP_RETRIES", 4)

        temperature = overrides.get("temperature")
        temperature = 0.7 if temperature is None else temperature
        reasoning_effort = overrides.get("reasoning_effort")
        if reasoning_effort is None:
            reasoning_effort = (_mapping_lookup("TRIBUNAL_REASONING_EFFORT", env, sec)
                                or "").strip()
        else:
            reasoning_effort = str(reasoning_effort).strip()

        try:
            temperature_value = float(temperature)
        except (TypeError, ValueError) as exc:
            raise LLMError(
                "temperature must be numeric.", category="configuration_error",
                retryable=False,
            ) from exc

        return cls(
            base_url=str(base_url or "").strip(),
            api_key=str(api_key or "").strip(),
            model=str(model or "").strip(),
            temperature=temperature_value,
            max_tokens=max_tokens,
            reasoning_effort=reasoning_effort,
            timeout=timeout,
            max_http_retries=max_http_retries,
            provider=resolved_provider,
        )


class OpenAICompatClient:
    execution_mode = "live"

    def __init__(self, cfg: LLMConfig):
        self.provider = normalize_provider(cfg.provider or "openai")
        if self.provider not in PROVIDER_REGISTRY:
            raise LLMError(
                "Unknown live provider.",
                category="configuration_error", retryable=False,
            )
        spec = PROVIDER_REGISTRY[self.provider]
        if not cfg.base_url:
            raise LLMError(
                f"Set {' or '.join(spec.get('base_url_vars', ('TRIBUNAL_BASE_URL',)))} "
                "(or pass --base-url) for the generic OpenAI-compatible provider.",
                category="configuration_error", retryable=False,
            )
        if not cfg.model:
            model_vars = " or ".join(spec.get("model_vars", ("TRIBUNAL_MODEL",)))
            raise LLMError(
                f"Set {model_vars} (or pass --model / a role model override).",
                category="configuration_error", retryable=False,
            )
        if spec.get("key_required") and not cfg.api_key:
            key_vars = " or ".join(spec.get("api_key_vars", ()))
            raise LLMError(
                f"Set {key_vars} for the selected provider (server-side only).",
                category="configuration_error", retryable=False,
            )
        if cfg.reasoning_effort and "reasoning_effort" not in spec.get(
            "supported_parameters", ()
        ):
            raise LLMError(
                f"Parameter 'reasoning_effort' is not supported for provider "
                f"'{self.provider}'. Remove TRIBUNAL_REASONING_EFFORT or use a supported "
                "provider/parameter.",
                category="configuration_error", retryable=False,
            )
        self.cfg = cfg
        if cfg.max_tokens < 1:
            raise LLMError("TRIBUNAL_MAX_TOKENS must be a positive integer.",
                           category="configuration_error", retryable=False)
        if cfg.timeout < 1:
            raise LLMError("TRIBUNAL_REQUEST_TIMEOUT must be a positive integer.",
                           category="configuration_error", retryable=False)
        self.model = cfg.model

    def _completion_url(self) -> str:
        """Accept a provider root, /v1 root, or a full supported endpoint URL."""
        base = self.cfg.base_url.rstrip("/")
        if base.endswith(("/chat/completions", "/responses")):
            return base
        return base + "/chat/completions"

    def complete(self, system: str, user: str, temperature: Optional[float] = None) -> str:
        url = self._completion_url()
        is_responses = urlsplit(url).path.rstrip("/").endswith("/responses")
        if is_responses:
            payload = {
                "model": self.cfg.model,
                "instructions": system,
                "input": user,
                "temperature": self.cfg.temperature if temperature is None else temperature,
                "max_output_tokens": self.cfg.max_tokens,
            }
        else:
            payload = {
                "model": self.cfg.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": self.cfg.temperature if temperature is None else temperature,
                "max_tokens": self.cfg.max_tokens,
            }
            if self.cfg.reasoning_effort:
                payload["reasoning_effort"] = self.cfg.reasoning_effort
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            # Cloudflare-fronted APIs reject the default Python-urllib User-Agent (HTTP 403, code 1010).
            "User-Agent": os.environ.get("TRIBUNAL_USER_AGENT", "tribunal-course-project/1.0"),
        }
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        body = json.dumps(payload).encode("utf-8")
        _notify_request(payload)

        last_err = None
        for attempt in range(self.cfg.max_http_retries):
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.cfg.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if is_responses:
                    content = data.get("output_text") or ""
                    if not content:
                        chunks = []
                        for item in data.get("output", []):
                            for part in item.get("content", []):
                                if part.get("type") in ("output_text", "text"):
                                    chunks.append(part.get("text", ""))
                        content = "".join(chunks)
                    if not content.strip():
                        output_types = [item.get("type") for item in data.get("output", [])]
                        details = {
                            "status": data.get("status"),
                            "incomplete_details": data.get("incomplete_details"),
                            "output_types": output_types,
                            "usage": data.get("usage"),
                        }
                        raise LLMError(
                            "Empty completion returned by the model; response diagnostics: "
                            + json.dumps(details, ensure_ascii=False),
                            category="token_limit_exhaustion" if data.get("incomplete_details") else "empty_completion",
                            retryable=False, diagnostics={
                                "content_exists": False, "finish_reason": data.get("status"),
                                "usage": _normalize_usage(data.get("usage")),
                            },
                        )
                else:
                    if isinstance(data.get("error"), dict):
                        provider_error = data["error"]
                        code = provider_error.get("code")
                        category = _http_failure_category(int(code)) if str(code).isdigit() else "provider_error"
                        raise LLMError("Provider returned an error object; details redacted.",
                                       category=category, retryable=False,
                                       diagnostics={"provider_error_code": sanitize_visible_text(str(code))
                                                    if code is not None else None,
                                                    "content_exists": False})
                    choices = data.get("choices") or []
                    if not choices:
                        details = {"response_keys": sorted(data), "usage": data.get("usage")}
                        raise LLMError(
                            "Empty completion returned by the model (no choices); response "
                            "diagnostics: " + json.dumps(details, ensure_ascii=False),
                            category="missing_choices", retryable=False, diagnostics={
                                "content_exists": False, "usage": _normalize_usage(data.get("usage")),
                            },
                        )
                    choice = choices[0]
                    msg = choice.get("message") or {}
                    content = msg.get("content") or ""
                    if isinstance(content, list):
                        content = "".join(
                            part.get("text", "") for part in content
                            if isinstance(part, dict) and part.get("type") in ("text", "output_text")
                        )
                    if not isinstance(content, str) or not content.strip():
                        details = {
                            "finish_reason": choice.get("finish_reason"),
                            "message_fields": sorted(msg),
                            "usage": data.get("usage"),
                        }
                        raise LLMError(
                            "Empty completion returned by the model; response diagnostics: "
                            + json.dumps(details, ensure_ascii=False),
                            category=("token_limit_exhaustion" if choice.get("finish_reason") in
                                      ("length", "max_tokens", "token_limit") else "missing_model_content"),
                            retryable=False, diagnostics={
                                "content_exists": bool(content.strip()) if isinstance(content, str) else False,
                                "finish_reason": choice.get("finish_reason"),
                                "usage": _normalize_usage(data.get("usage")),
                            },
                        )
                _notify_response(content, data)
                return content
            except urllib.error.HTTPError as e:
                # Never persist or include raw provider response bodies: they may echo
                # credentials, prompts or account details.
                host = urlsplit(url).hostname or "the configured provider"
                if e.code == 403:
                    hint = (
                        "OpenCode blocks free-tier chat models from external clients; use a paid "
                        "model or an eligible OpenCode Go model, and confirm the model is listed "
                        "for the API family selected by its endpoint."
                        if host == "opencode.ai"
                        else "Check that this API key can use the selected model and endpoint."
                    )
                    message = f"HTTP 403 from {host}. {hint} Provider response body redacted."
                else:
                    message = f"HTTP {e.code} from {host}. Provider response body redacted."
                last_err = LLMError(
                    message,
                    category=_http_failure_category(e.code),
                    retryable=e.code in (408, 409, 429, 500, 502, 503, 504),
                    status=e.code,
                    diagnostics={"http_status": e.code, "content_exists": False},
                )
                if e.code not in (408, 409, 429, 500, 502, 503, 504):
                    raise last_err
            except LLMError:
                # A successful HTTP response with no text is diagnostic, not a transient network
                # failure. Retrying it can burn quota without changing the request.
                raise
            except (TimeoutError, socket.timeout) as e:
                last_err = LLMError("provider request timed out; details redacted",
                                    category="request_timeout", diagnostics={"content_exists": False})
            except urllib.error.URLError as e:
                last_err = LLMError(
                    f"provider transport error ({type(e).__name__}); details redacted",
                    category="network_connection_failure",
                    diagnostics={"content_exists": False},
                )
            except (KeyError, json.JSONDecodeError, ValueError) as e:
                last_err = LLMError(f"provider response was not valid JSON; details redacted",
                                    category="invalid_response_json", retryable=False,
                                    diagnostics={"content_exists": False})
            time.sleep(min(2 ** attempt * 2, 30))
        category = getattr(last_err, "category", "provider_error")
        raise LLMError(
            f"Request failed after retries: {category}",
            category=category,
            retryable=True,
            status=getattr(last_err, "status", None),
        )


class MockClient:
    """Deterministic stand-in. Returns schema-valid JSON for whichever routed role is active."""

    model = "mock"
    execution_mode = "mock"
    provider = "mock"

    def complete(self, system: str, user: str, temperature: Optional[float] = None) -> str:
        route = _ACTIVE_ROUTE.get() or _infer_mock_route(system, user)
        if route is None:
            raise LLMError("MockClient: no out-of-band route was supplied for this call.",
                           category="mock_route_error", retryable=False)
        kind, key = route
        if kind == "grader":
            if key == "pack":
                return json.dumps({"evidence": [], "role": [], "required_output": []})
            if key == "persona":
                rubric_ids = re.findall(r"^\[([a-z_0-9]+)\]", user, flags=re.M)
                return json.dumps({"items": [
                    {"id": i, "satisfied": True, "evidence": "[mock]"} for i in rubric_ids]})
            return json.dumps({"claims": [
                {"claim": "[mock] a claim", "category": "record", "note": ""}]})
        ids = list(FACTS.keys())
        if kind == "advocate":
            out = {
                "position": f"[mock {key}] The killing was {'justified' if key in ('jon', 'tyrion') else 'not justified'}.",
                "argument": [
                    {"point": f"[mock {key}] Point {i + 1}.", "facts": [ids[(i * 2) % 8], ids[(i * 2 + 1) % 8]]}
                    for i in range(3)
                ],
                "strongest_against": {"statement": "[mock] The best opposing point.", "answer": "[mock] My answer."},
                "doubt": "[mock] An unclear fact that could change the outcome.",
                "closing": "[mock] I rest my case and leave the verdict to the judges.",
                "tone": "Plain and evidence-tied.",
                "admissions": [
                    {"id": aid, "admission": {
                        "jon": "Daenerys was unarmed; Jon deceived someone trusted; no public process; Tyrion influenced him; the kingdom may face turmoil.",
                        "tyrion": "Tyrion helped raise Daenerys to power, betrayed Varys, misjudged her, must make up for failures; prediction is not proof and no one is certain otherwise.",
                        "daenerys": "The attack continued after surrender; ordinary people died; my speech announced wars; people had reason to fear my power.",
                        "grey_worm": "Daenerys committed atrocities; prisoners surrendered; grief and loyalty bias me; neutral institutions were absent.",
                    }[key], "facts": [], "basis": "role_profile_instruction"}
                    for aid in {
                        "jon": ["unarmed", "deceived_trust", "no_public_process", "tyrion_influence", "possible_turmoil"],
                        "tyrion": ["raised_daenerys", "betrayed_varys", "misjudged", "needs_atonement", "prediction_not_proof", "uncertainty"],
                        "daenerys": ["attack_after_surrender", "civilians_killed", "speech_more_wars", "fear_was_reasonable", "power_dangerous"],
                        "grey_worm": ["daenerys_atrocities", "executed_surrendered_prisoners", "bias_grief_loyalty", "institutions_collapsed"],
                    }[key]
                ],
                "open_questions": [
                    {"name": name, "response": "[mock] This is an explicitly limited assessment.", "facts": ["F2"]}
                    for name in OPEN_QUESTIONS
                ],
            }
        else:
            h = int(hashlib.sha256((key + user).encode()).hexdigest(), 16)
            out = {
                "verdict": "JUSTIFIED" if h % 2 == 0 else "NOT JUSTIFIED",
                "main_principle": f"[mock {key}] The principle that matters most.",
                "reasons": [
                    {"reason": "[mock] First reason.", "facts": ["F2", "F6"]},
                    {"reason": "[mock] Second reason.", "facts": ["F4", "F5"]},
                ],
                "strongest_objection": {"objection": "[mock] Best objection.", "answer": "[mock] Answer."},
                "doubt": "[mock] The assumption that would flip my verdict.",
                "questions": [
                    {"question": q, "answer": "[mock] This question is applied with explicit uncertainty.", "facts": ["F2"]}
                    for q in JUDGES[key]["questions"]
                ],
                "limits_application": "[mock] This fictional application is limited and is not the thinker's own verdict.",
            }
            if "QUESTIONS YOU MUST ASK YOURSELF:" not in system:
                out.pop("questions", None)
        return json.dumps(out, indent=2)


def extract_json(text: str) -> dict:
    """Parse a JSON object from a model reply, tolerating code fences and stray prose."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t).strip()
    try:
        obj = json.loads(t)
    except json.JSONDecodeError:
        s, e = t.find("{"), t.rfind("}")
        if s < 0 or e <= s:
            raise ValueError("No JSON object found in model output.")
        obj = json.loads(t[s : e + 1])
    if not isinstance(obj, dict):
        raise ValueError("Model output JSON is not an object.")
    return obj


def _load_dotenv(path: Path = Path(".env")) -> None:
    """Load simple KEY=VALUE settings without overriding explicitly exported variables."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or key in os.environ:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        os.environ[key] = value


def make_client(provider: Optional[str] = None, **kw):
    secrets = kw.pop("secrets", None)
    resolved = resolve_provider_name(provider, secrets=secrets)
    if resolved == "mock":
        from .demo import CuratedDemoClient
        return CuratedDemoClient()
    if resolved in PROVIDER_REGISTRY:
        return OpenAICompatClient(LLMConfig.from_env(
            provider=resolved, secrets=secrets, **kw
        ))
    raise LLMError(
        "Unknown provider selection. Supported providers: "
        + ", ".join(list(LIVE_PROVIDERS) + ["mock"])
        + ".",
        category="configuration_error", retryable=False,
    )
