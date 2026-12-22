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
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlsplit

from .facts import FACTS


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


class LLMError(RuntimeError):
    """Provider/configuration error with a sanitized category for audit records."""

    def __init__(self, message: str, *, category: str = "provider_error",
                 retryable: bool = True, status: Optional[int] = None):
        super().__init__(message)
        self.category = category
        self.retryable = retryable
        self.status = status


_SECRET_KEY_RE = re.compile(r"\bsk-[A-Za-z0-9_-]{4,}\b")
_BEARER_RE = re.compile(r"(?i)\bbearer\s+[^\s\"']+")
_CREDENTIAL_RE = re.compile(
    r"(?i)\b(authorization|api[_-]?key|access[_-]?token|token|secret|password)\s*[:=]\s*[^\s\"']+"
)
_HIDDEN_REASONING_KEYS = {
    "reasoning_content", "reasoning", "chain_of_thought", "hidden_reasoning",
    "internal_reasoning", "internal_monologue", "thinking", "thoughts",
}


def sanitize_visible_text(text: str, limit: Optional[int] = None) -> str:
    """Redact credential-like fragments without changing normal prompt formatting."""
    value = str(text)
    value = _SECRET_KEY_RE.sub("[redacted-key]", value)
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

    def snapshot(self) -> dict:
        """Sanitized effective configuration safe to persist in audit metadata."""
        return {
            "base_url": _safe_url(self.base_url),
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "reasoning_effort": self.reasoning_effort,
            "timeout": self.timeout,
            "max_http_retries": self.max_http_retries,
        }

    @classmethod
    def from_env(cls, **overrides) -> "LLMConfig":
        _load_dotenv()
        try:
            max_tokens = int(os.environ.get("TRIBUNAL_MAX_TOKENS", "1800"))
        except ValueError as e:
            raise LLMError("TRIBUNAL_MAX_TOKENS must be a positive integer.") from e
        if max_tokens < 1:
            raise LLMError("TRIBUNAL_MAX_TOKENS must be a positive integer.")
        cfg = cls(
            base_url=os.environ.get("TRIBUNAL_BASE_URL", ""),
            api_key=os.environ.get("TRIBUNAL_API_KEY", ""),
            model=os.environ.get("TRIBUNAL_MODEL", ""),
            max_tokens=max_tokens,
            reasoning_effort=os.environ.get("TRIBUNAL_REASONING_EFFORT", "").strip(),
        )
        for k, v in overrides.items():
            if v is not None:
                setattr(cfg, k, v)
        return cfg


class OpenAICompatClient:
    execution_mode = "live"
    provider = "openai_compatible"

    def __init__(self, cfg: LLMConfig):
        if not cfg.base_url or not cfg.model:
            raise LLMError(
                "Set TRIBUNAL_BASE_URL and TRIBUNAL_MODEL (and TRIBUNAL_API_KEY if the "
                "provider needs one), or pass --base-url / --model.",
                category="configuration_error", retryable=False,
            )
        self.cfg = cfg
        if cfg.max_tokens < 1:
            raise LLMError("TRIBUNAL_MAX_TOKENS must be a positive integer.",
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
                            category="empty_completion", retryable=False,
                        )
                else:
                    choices = data.get("choices") or []
                    if not choices:
                        details = {"response_keys": sorted(data), "usage": data.get("usage")}
                        raise LLMError(
                            "Empty completion returned by the model (no choices); response "
                            "diagnostics: " + json.dumps(details, ensure_ascii=False),
                            category="empty_completion", retryable=False,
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
                            category="empty_completion", retryable=False,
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
                    category="provider_http_error",
                    retryable=e.code in (408, 409, 429, 500, 502, 503, 504),
                    status=e.code,
                )
                if e.code not in (408, 409, 429, 500, 502, 503, 504):
                    raise last_err
            except LLMError:
                # A successful HTTP response with no text is diagnostic, not a transient network
                # failure. Retrying it can burn quota without changing the request.
                raise
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError, ValueError) as e:
                last_err = LLMError(
                    f"provider transport error ({type(e).__name__}); details redacted",
                    category="provider_network_error",
                )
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
            }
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


def make_client(provider: str, **kw):
    if provider == "mock":
        from .demo import CuratedDemoClient
        return CuratedDemoClient()
    if provider == "openai":
        return OpenAICompatClient(LLMConfig.from_env(**kw))
    raise LLMError(f"Unknown provider: {provider}")
