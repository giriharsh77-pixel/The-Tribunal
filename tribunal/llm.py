"""LLM backends.

* OpenAICompatClient: any OpenAI-compatible /chat/completions endpoint. This covers OpenCode
  Zen / OpenRouter / Gemini's OpenAI-compatible endpoint / vLLM on your HPC / Ollama.
  You only change base_url, api_key and model.
* MockClient: deterministic fake model so the pipeline can run without network or cost.

Standard library only (urllib), so there is nothing to install.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

from .facts import FACTS


class LLMError(RuntimeError):
    pass


@dataclass
class LLMConfig:
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    temperature: float = 0.7
    max_tokens: int = 1800
    reasoning_effort: str = ""
    timeout: int = 180
    max_http_retries: int = 4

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
    def __init__(self, cfg: LLMConfig):
        if not cfg.base_url or not cfg.model:
            raise LLMError(
                "Set TRIBUNAL_BASE_URL and TRIBUNAL_MODEL (and TRIBUNAL_API_KEY if the "
                "provider needs one), or pass --base-url / --model."
            )
        self.cfg = cfg
        if cfg.max_tokens < 1:
            raise LLMError("TRIBUNAL_MAX_TOKENS must be a positive integer.")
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
                            + json.dumps(details, ensure_ascii=False)
                        )
                else:
                    choices = data.get("choices") or []
                    if not choices:
                        details = {"response_keys": sorted(data), "usage": data.get("usage")}
                        raise LLMError(
                            "Empty completion returned by the model (no choices); response "
                            "diagnostics: " + json.dumps(details, ensure_ascii=False)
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
                            + json.dumps(details, ensure_ascii=False)
                        )
                return content
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:500]
                if e.code == 403:
                    host = urlsplit(url).hostname or "the configured provider"
                    hint = (
                        "OpenCode blocks free-tier chat models from external clients; use a paid "
                        "model or an eligible OpenCode Go model, and confirm the model is listed "
                        "for the API family selected by its endpoint."
                        if host == "opencode.ai"
                        else "Check that this API key can use the selected model and endpoint, "
                        "and review the provider's 403 response below."
                    )
                    last_err = LLMError(f"HTTP 403 from {host}. {hint} Provider response: {detail}")
                else:
                    last_err = LLMError(f"HTTP {e.code}: {detail}")
                if e.code not in (408, 409, 429, 500, 502, 503, 504):
                    raise last_err
            except LLMError:
                # A successful HTTP response with no text is diagnostic, not a transient network
                # failure. Retrying it can burn quota without changing the request.
                raise
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
                last_err = LLMError(f"{type(e).__name__}: {e}")
            time.sleep(min(2 ** attempt * 2, 30))
        raise LLMError(f"Request failed after retries: {last_err}")


class MockClient:
    """Deterministic stand-in. Returns schema-valid JSON for whichever role the prompt names."""

    model = "mock"

    def complete(self, system: str, user: str, temperature: Optional[float] = None) -> str:
        m = re.search(r"\[ROLE:(advocate|judge|grader):([a-z_]+)\]", system)
        if not m:
            raise LLMError("MockClient: no role marker in system prompt.")
        kind, key = m.group(1), m.group(2)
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
        return MockClient()
    if provider == "openai":
        return OpenAICompatClient(LLMConfig.from_env(**kw))
    raise LLMError(f"Unknown provider: {provider}")
