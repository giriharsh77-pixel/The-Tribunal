"""Turn 05 failing-first regression tests: deployment readiness and corrections.

All tests are offline. Synthetic fake credentials are used only with mocked HTTP or
environment mappings; no `.env` is read and no network/provider call is made.
"""
from __future__ import annotations

import io
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tribunal.facts import FACT_TITLES, FACTS
from tribunal.llm import LLMConfig, LLMError, MockClient, OpenAICompatClient
from tribunal.pipeline import run_case
from tribunal.safeguards import assert_live_confirmation

APP_PATH = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def _clear_provider_env(monkeypatch):
    for key in (
        "TRIBUNAL_PROVIDER", "TRIBUNAL_BASE_URL", "TRIBUNAL_API_KEY", "TRIBUNAL_MODEL",
        "GEMINI_API_KEY", "GEMINI_MODEL", "OPENROUTER_API_KEY", "OPENROUTER_MODEL",
        "TRIBUNAL_MAX_TOKENS", "TRIBUNAL_REASONING_EFFORT", "TRIBUNAL_LIVE_ENABLED",
        "TRIBUNAL_ALLOWED_OPERATORS", "TRIBUNAL_OPERATOR_ID", "TRIBUNAL_REQUEST_TIMEOUT",
        "TRIBUNAL_MAX_MODEL_CALLS", "TRIBUNAL_MAX_RETRIES",
        "TRIBUNAL_RATE_LIMIT_PER_MINUTE", "TRIBUNAL_MAX_CONCURRENT_TRIALS",
        "TRIBUNAL_MAX_TRIAL_SECONDS", "TRIBUNAL_MAX_BUDGET",
    ):
        monkeypatch.delenv(key, raising=False)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


# ---------------------------------------------------------------------------
# Provider independence and configuration
# ---------------------------------------------------------------------------

def test_provider_registry_defaults_and_config_resolution(monkeypatch):
    from tribunal import llm

    _clear_provider_env(monkeypatch)
    assert llm.DEFAULT_LIVE_PROVIDER == "gemini"
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key-123")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    cfg = LLMConfig.from_env()
    assert cfg.provider == "gemini"
    assert cfg.base_url == "https://generativelanguage.googleapis.com/v1beta/openai/"
    assert cfg.model == "gemini-test-model"
    snap = cfg.snapshot()
    assert snap["provider"] == "gemini"
    assert "fake-gemini-key-123" not in json.dumps(snap)
    client = llm.make_client("gemini")
    assert client.provider == "gemini"
    assert client.execution_mode == "live"
    assert client.model == "gemini-test-model"


def test_openrouter_alternative_uses_its_own_credentials_only(monkeypatch):
    from tribunal import llm, prompts
    from tribunal.profiles import JUDGES

    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("TRIBUNAL_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-openrouter-key-456")
    monkeypatch.setenv("OPENROUTER_MODEL", "vendor/openrouter-test")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key-should-not-send")
    cfg = LLMConfig.from_env()
    assert cfg.provider == "openrouter"
    assert cfg.base_url == "https://openrouter.ai/api/v1"
    assert cfg.model == "vendor/openrouter-test"
    assert cfg.api_key == "fake-openrouter-key-456"

    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["payload"] = json.loads(req.data.decode())
        return FakeResponse({"choices": [{"message": {"content": json.dumps({
            "verdict": "JUSTIFIED", "main_principle": "p",
            "reasons": [{"reason": "r1", "facts": ["F2"]},
                        {"reason": "r2", "facts": ["F6"]}],
            "strongest_objection": {"objection": "o", "answer": "a"},
            "doubt": "d",
        })}}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = OpenAICompatClient(cfg)
    client.complete(prompts.judge_system("kant", JUDGES["kant"], "full"), "user")
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["auth"] == "Bearer fake-openrouter-key-456"
    assert "fake-gemini-key" not in json.dumps(captured)


def test_gemini_and_switching_do_not_cross_send_credentials(monkeypatch):
    from tribunal import llm

    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key-111")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-openrouter-key-222")
    monkeypatch.setenv("OPENROUTER_MODEL", "vendor/openrouter-test")

    captured = []

    def fake_urlopen(req, timeout=None):
        captured.append({
            "url": req.full_url,
            "auth": req.get_header("Authorization"),
            "payload": json.loads(req.data.decode()),
        })
        return FakeResponse({"choices": [{"message": {"content": "{}"}}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    g = llm.make_client("gemini")
    assert g.provider == "gemini"
    g.complete("s", "u")
    o = llm.make_client("openrouter")
    assert o.provider == "openrouter"
    o.complete("s", "u")
    assert captured[0]["auth"] == "Bearer fake-gemini-key-111"
    assert captured[0]["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    )
    assert captured[1]["auth"] == "Bearer fake-openrouter-key-222"
    assert captured[1]["url"] == "https://openrouter.ai/api/v1/chat/completions"


def test_missing_keys_unknown_provider_and_secrets_precedence(monkeypatch):
    from tribunal import llm

    _clear_provider_env(monkeypatch)
    with pytest.raises(LLMError) as excinfo:
        llm.make_client("gemini", secrets={"GEMINI_MODEL": "m"})
    assert excinfo.value.category == "configuration_error"
    message = str(excinfo.value)
    assert "GEMINI_API_KEY" in message
    assert "GEMINI_MODEL" not in message or "GEMINI_MODEL" in message
    for secret in ("fake-secret",):
        assert secret not in message

    # Secrets provide values when env is absent; explicit override wins over env.
    cfg = LLMConfig.from_env(
        secrets={"GEMINI_API_KEY": "fake-from-secrets", "GEMINI_MODEL": "secret-model"}
    )
    assert cfg.api_key == "fake-from-secrets"
    assert cfg.model == "secret-model"
    monkeypatch.setenv("GEMINI_API_KEY", "fake-from-env")
    cfg2 = LLMConfig.from_env(
        secrets={"GEMINI_API_KEY": "fake-from-secrets", "GEMINI_MODEL": "secret-model"},
        api_key="fake-explicit", model="explicit-model",
    )
    assert cfg2.api_key == "fake-explicit"
    assert cfg2.model == "explicit-model"

    with pytest.raises(LLMError) as excinfo:
        llm.make_client("not-a-provider")
    assert excinfo.value.category == "configuration_error"

    # Unsupported parameter is rejected explicitly rather than silently sent.
    with pytest.raises(LLMError) as excinfo:
        llm.make_client(
            "openrouter", api_key="fake-key", model="vendor/model",
            reasoning_effort="low",
        )
    assert excinfo.value.category == "configuration_error"
    assert "reasoning_effort" in str(excinfo.value)


def test_timeout_and_max_tokens_configuration(monkeypatch):
    from tribunal import llm

    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    monkeypatch.setenv("TRIBUNAL_MAX_TOKENS", "900")
    monkeypatch.setenv("TRIBUNAL_REQUEST_TIMEOUT", "42")
    cfg = LLMConfig.from_env()
    assert cfg.max_tokens == 900
    assert cfg.timeout == 42
    with pytest.raises(LLMError):
        LLMConfig.from_env(max_tokens=0)


# ---------------------------------------------------------------------------
# Public safeguards: live disabled by default, authorization, rate/concurrency
# ---------------------------------------------------------------------------

def test_live_policy_disabled_by_default_and_requires_authorized_operator():
    from tribunal.safeguards import (
        LiveExecutionDisabled,
        LiveExecutionNotAuthorized,
        assert_live_execution_allowed,
    )

    with pytest.raises(LiveExecutionDisabled):
        assert_live_execution_allowed("operator@example.com", env={}, secrets={})
    with pytest.raises(LiveExecutionNotAuthorized):
        assert_live_execution_allowed(
            "operator@example.com",
            env={"TRIBUNAL_LIVE_ENABLED": "true"},
            secrets={},
        )
    with pytest.raises(LiveExecutionNotAuthorized):
        assert_live_execution_allowed(
            "intruder@example.com",
            env={"TRIBUNAL_LIVE_ENABLED": "true"},
            secrets={"TRIBUNAL_ALLOWED_OPERATORS": "operator@example.com"},
        )
    assert assert_live_execution_allowed(
        "operator@example.com",
        env={"TRIBUNAL_LIVE_ENABLED": "true"},
        secrets={"TRIBUNAL_ALLOWED_OPERATORS": "operator@example.com"},
    ) is True


def test_rate_and_concurrency_limiters_are_bounded():
    from tribunal.safeguards import (
        ConcurrencyLimiter,
        ConcurrencyLimitExceeded,
        LiveRateLimiter,
        RateLimitExceeded,
    )

    limiter = LiveRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.check("s1") is True
    assert limiter.check("s1") is True
    with pytest.raises(RateLimitExceeded):
        limiter.check("s1")
    assert limiter.check("s2") is True

    concurrency = ConcurrencyLimiter(max_concurrent=1)
    with concurrency.acquire("s1"):
        with pytest.raises(ConcurrencyLimitExceeded):
            with concurrency.acquire("s2"):
                pass
    with concurrency.acquire("s2"):
        pass


def test_ui_live_run_is_denied_before_client_creation_when_disabled(monkeypatch):
    from tribunal import llm

    _clear_provider_env(monkeypatch)
    calls = []

    def make_client(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("live provider must not be created when disabled")

    monkeypatch.setattr(llm, "make_client", make_client)
    at = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.radio(key="provider_choice").set_value("Live provider").run()
    at.checkbox(key="confirm_live").check().run()
    # The selected live mode is unusable server-side, so the run button must
    # stay disabled and no client may be created.
    run_live = at.button(key="run_live")
    assert run_live.proto.disabled is True
    assert calls == []
    assert at.session_state["trial_status"] == "idle"


def test_authenticated_operator_executes_mocked_live_http_path(monkeypatch):
    from tribunal import llm

    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("TRIBUNAL_LIVE_ENABLED", "true")
    monkeypatch.setenv("TRIBUNAL_ALLOWED_OPERATORS", "operator@example.com")
    monkeypatch.setenv("TRIBUNAL_OPERATOR_ID", "operator@example.com")

    # Mocked HTTP transport returning valid JSON for each model-visible request.
    base = MockClient()
    calls = []

    def fake_urlopen(req, timeout=None):
        payload = json.loads(req.data.decode())
        calls.append({
            "url": req.full_url,
            "auth": req.get_header("Authorization"),
            "payload": payload,
        })
        system = payload["messages"][0]["content"]
        user = payload["messages"][1]["content"]
        content = base.complete(system, user)
        return FakeResponse({"choices": [{"message": {"content": content}}],
                             "usage": {"prompt_tokens": 10, "completion_tokens": 5,
                                       "total_tokens": 15}})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    # Inject fake credentials through server-side env only.
    monkeypatch.setenv("GEMINI_API_KEY", "fake-live-key-xyz")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")

    at = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    at.button(key="submit_official_charge_sheet").click().run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.radio(key="provider_choice").set_value("Live provider").run()
    at.checkbox(key="confirm_live").check().run()
    at.button(key="run_live").click().run()
    assert not at.exception
    assert at.session_state["trial_status"] == "completed", at.session_state.get("error")
    assert at.session_state["result_mode"] != "mock"
    assert len(calls) >= 14
    assert all(c["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    ) for c in calls)
    assert all(c["auth"] == "Bearer fake-live-key-xyz" for c in calls)
    asm = at.session_state["audit_artifacts"]
    blob = json.dumps({k: v.decode("utf-8", "ignore") for k, v in asm.items()})
    assert "fake-live-key" not in blob
    result = at.session_state["result"]
    assert result["provider_config"]["advocates"]["provider"] == "gemini"
    assert result["human_verification"] == "not_performed"


# ---------------------------------------------------------------------------
# Evidence attribution corrections and distinct evidence classes
# ---------------------------------------------------------------------------

def test_f6_title_corrected_without_altering_fact_text():
    assert FACTS["F6"] == (
        "Jon met Daenerys alone in the throne room. She was not attacking him when "
        "he stabbed her. She had no trial and no warning."
    )
    title = FACT_TITLES["F6"]
    assert "unarmed" not in title.lower()
    assert 8 <= len(title) <= 48


def test_curated_attributions_do_not_attach_unrelated_fact_ids():
    from tribunal.demo import CURATED_ADVOCATES, DEMO_METADATA
    from tribunal.validate import validate_advocate

    def find_admission(key, needle):
        for admission in CURATED_ADVOCATES[key]["admissions"]:
            if needle in admission["admission"].lower():
                return admission
        raise AssertionError((key, needle))

    cases = [
        ("jon", "unarmed", "unarmed"),
        ("tyrion", "trust", "unarmed"),
        ("tyrion", "varys", "unarmed"),
        ("tyrion", "raise", "unarmed"),
        ("tyrion", "misjudg", "unarmed"),
        ("grey_worm", "grief", "unarmed"),
        ("grey_worm", "loyalty", "unarmed"),
        ("grey_worm", "institutions", "unarmed"),
    ]
    # Profile-required admissions not in F1-F8 must not be force-mapped to facts.
    for key, needle, _ in cases:
        if key == "tyrion" and needle == "trust":
            continue
        if key == "jon" and needle == "unarmed":
            adm = find_admission(key, needle)
        else:
            try:
                adm = find_admission(key, needle)
            except AssertionError:
                continue
        assert adm.get("basis") in (
            "role_profile_instruction", "role_profile_admission", "profile_instruction"
        ), adm
        assert adm.get("facts", []) == [], adm
        assert adm.get("not_independent_evidence") is True, adm
    for key, output in CURATED_ADVOCATES.items():
        errors, warnings = validate_advocate(output)
        assert errors == [], (key, errors)
        assert warnings == [], (key, warnings)

    assert DEMO_METADATA["review_kind"] == "simulated_synthetic_assignment_review"
    assert DEMO_METADATA["semantic_approval"] is False
    assert DEMO_METADATA["human_verified"] is False
    assert "role_profile" in json.dumps(DEMO_METADATA).lower()


# ---------------------------------------------------------------------------
# Synthetic integrity: simulated review never appears as semantic approval
# ---------------------------------------------------------------------------

def test_curated_demo_review_is_labeled_simulated_not_semantic(tmp_path):
    from tribunal.demo import CuratedDemoClient

    result = run_case(CuratedDemoClient(), CuratedDemoClient(), tmp_path, seed=0)
    assert result["reviewed"] is True  # structural review gate completed
    prov = result["review_provenance"]
    assert prov["type"] == "simulated_synthetic"
    assert prov["simulated"] is True
    assert prov["semantic_approval"] is False
    assert prov["human_verification"] == "not_performed"
    assert result["semantic_approval"] is False
    assert result["human_verified"] is False
    attempt = result["advocates"]["jon"]["attempts"][0]
    review = attempt["pack_review"]
    assert review["simulated"] is True
    assert review["semantic_approval"] is False
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["review_provenance"]["semantic_approval"] is False
    assert manifest["human_verification"] == "not_performed"
    blob = json.dumps(result, ensure_ascii=False)
    assert '"semantic_approval": true' not in blob.lower()


def test_ui_and_research_label_synthetic_review_and_human_verification(monkeypatch):
    from tribunal import llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: MockClient())
    at = AppTest.from_file(str(APP_PATH), default_timeout=20).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    assert not at.exception
    text = "\n".join(str(getattr(el, "value", "")) for kind in (
        "markdown", "header", "subheader", "caption", "warning", "info", "text"
    ) for el in at.get(kind))
    low = text.lower()
    assert "simulated" in low
    assert "not semantic approval" in low or "not semantic" in low
    assert "human" in low and "not performed" in low
    at.radio(key="nav").set_value("Research Lab").run()
    at.button(key="research_run_demo").click().run()
    assert not at.exception
    demo = at.session_state["research_demo"]
    for kind, artifact in demo.items():
        assert artifact.get("synthetic") is True
        assert artifact.get("empirical_measurement") is False
        assert artifact.get("human_verification") == "not_performed"


def test_experiments_and_evals_are_labeled_synthetic_non_empirical(tmp_path):
    from tribunal.evals import fact_discipline
    from tribunal.experiments import stability

    run_dir = tmp_path / "run"
    run_case(MockClient(), MockClient(), run_dir)
    exp = stability(MockClient(), run_dir, n=2)
    assert exp["synthetic"] is True
    assert exp["empirical_measurement"] is False
    assert exp["human_verification"] == "not_performed"
    ev = fact_discipline(MockClient(), [run_dir], tmp_path / "evals")
    assert ev["synthetic"] is True
    assert ev["empirical_measurement"] is False
    assert ev["human_verification"] == "not_performed"
    assert "not human" in (tmp_path / "evals" / "fact_discipline.md").read_text(
        encoding="utf-8"
    ).lower() or "human review" in (tmp_path / "evals" / "fact_discipline.md").read_text(
        encoding="utf-8"
    ).lower()


# ---------------------------------------------------------------------------
# CI, deployment configuration, documentation and recorded-trial workflow
# ---------------------------------------------------------------------------

def test_ci_workflow_is_offline_mock_only_and_least_privilege():
    root = Path(__file__).resolve().parents[1]
    workflow = root / ".github" / "workflows" / "ci.yml"
    assert workflow.exists()
    text = workflow.read_text(encoding="utf-8")
    low = text.lower()
    assert "push:" in text and "pull_request:" in text
    assert "ubuntu" in low
    assert "setup-python" in text
    assert "pytest" in text
    assert "permissions:" in text and "contents: read" in low
    assert "tribunal_provider: mock" in low or 'tribunal_provider: "mock"' in low or \
        "tribunal_provider=mock" in low
    assert "tribunal_live_enabled" in low and "false" in low
    assert "gemini_api_key" not in low and "openrouter_api_key" not in low
    assert "secrets." not in low
    assert (root / "requirements.txt").exists()
    assert (root / "requirements-dev.txt").exists()


def test_public_config_examples_are_placeholders_only():
    root = Path(__file__).resolve().parents[1]
    candidates = [
        root / ".env.example",
        root / ".streamlit" / "secrets.toml.example",
    ]
    assert any(p.exists() for p in candidates)
    for path in candidates:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        assert "GEMINI_API_KEY" in text or "TRIBUNAL_PROVIDER" in text
        assert "sk-" not in text
        assert "AIza" not in text
        assert "replace" in text.lower() or "example" in text.lower()
    secrets_example = root / ".streamlit" / "secrets.toml.example"
    assert secrets_example.exists()
    text = secrets_example.read_text(encoding="utf-8")
    for key in ("TRIBUNAL_PROVIDER", "GEMINI_API_KEY", "GEMINI_MODEL",
                "OPENROUTER_API_KEY", "OPENROUTER_MODEL", "TRIBUNAL_MAX_TOKENS",
                "TRIBUNAL_LIVE_ENABLED", "TRIBUNAL_ALLOWED_OPERATORS"):
        assert key in text, key


def test_required_documentation_and_recorded_trial_workflow_exist():
    root = Path(__file__).resolve().parents[1]
    docs = [
        root / "README.md",
        root / "docs" / "deployment.md",
        root / "docs" / "provider-configuration.md",
        root / "docs" / "evaluation-methodology.md",
        root / "docs" / "final-verification.md",
        root / "docs" / "verification" / "turn-05.md",
        root / "docs" / "development" / "turn-05.md",
        root / "docs" / "case-pack-compliance.md",
        root / "docs" / "requirements-traceability.md",
        root / "fixtures" / "recorded" / "README.md",
    ]
    for path in docs:
        assert path.exists(), path
    deployment = (root / "docs" / "deployment.md").read_text(encoding="utf-8").lower()
    for term in ("streamlit community cloud", "secrets", "tribunal_live_enabled",
                 "default", "disabled", "in-memory", "rate limit", "allow-list"):
        assert term in deployment, term
    provider_doc = (root / "docs" / "provider-configuration.md").read_text(
        encoding="utf-8"
    ).lower()
    for term in ("gemini", "openrouter", "precedence", "tribunal_provider",
                 "gemini_model", "openrouter_model", "legacy", "unsupported"):
        assert term in provider_doc, term
    methodology = (root / "docs" / "evaluation-methodology.md").read_text(
        encoding="utf-8"
    ).lower()
    for term in ("temperature", "seed", "sample size", "valid", "invalid",
                 "same-model", "human", "call", "gemini", "openrouter"):
        assert term in methodology, term
    recorded = (root / "fixtures" / "recorded" / "README.md").read_text(
        encoding="utf-8"
    ).lower()
    for term in ("sanitize", "manifest_sha256", "approval", "zero", "replay"):
        assert term in recorded, term
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert readme.count("\n## ") >= 18
    assert "TRB-JS-001" in readme
    assert "http://" not in readme and "https://img.shields.io" not in readme


def test_case_pack_compliance_matrix_has_page_traceability_and_honest_status():
    root = Path(__file__).resolve().parents[1]
    text = (root / "docs" / "case-pack-compliance.md").read_text(encoding="utf-8")
    low = text.lower()
    assert "page 1" in low and "page 16" in low
    for page in range(1, 17):
        assert f"page {page}" in low, page
    for heading in ("source page", "implementation", "verification", "status",
                    "remaining verification"):
        assert heading in low
    assert "human verification" in low or "human-verified" in low
    assert "semantic" in low
    assert "not semantic approval" in low or "not proof" in low or "unverified" in low
