# Provider configuration

[Specification](../SPECIFICATION.md) · [Context](../CONTEXT.md) · [Deployment](deployment.md) ·
[Requirements traceability](requirements-traceability.md) · [Final verification](final-verification.md)

The tribunal is provider-independent: selecting a provider is configuration and registry data,
not a source-code edit or a separate build. The resolver and HTTP client live in
[`tribunal/llm.py`](../tribunal/llm.py); server-side execution policy lives in
[`tribunal/safeguards.py`](../tribunal/safeguards.py).

## 1. Supported providers

| Resolved provider | Role | Managed endpoint | Required key variable | Required model variable | Supported request parameters |
|---|---|---|---|---|---|
| `gemini` (default live) | Google Gemini default live provider | `https://generativelanguage.googleapis.com/v1beta/openai/` | `GEMINI_API_KEY` | `GEMINI_MODEL` | `temperature`, `max_tokens`, `reasoning_effort`, `timeout` |
| `openrouter` | OpenRouter alternative | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL` | `temperature`, `max_tokens`, `timeout` |
| `openai` | Generic OpenAI-compatible endpoint (legacy compatibility) | `TRIBUNAL_BASE_URL` (or `--base-url`) | `TRIBUNAL_API_KEY` if the endpoint needs one | `TRIBUNAL_MODEL` | `temperature`, `max_tokens`, `reasoning_effort`, `timeout`, `base_url` |
| `mock` | Offline curated synthetic demonstration | none | none | fixed `curated-synthetic-demo-v1` | none; zero provider calls |

Provider names are normalized case-insensitively. Accepted aliases include `google`,
`google_gemini` → `gemini`; `openrouter.ai` → `openrouter`; `openai_compatible`,
`openai-compatible`, `generic` → `openai`; and `offline` → `mock`. Unknown names fail with a
sanitized `configuration_error`. No paid provider is selected automatically: the only default
is `gemini` for live resolution, while public UI/batch defaults remain mock unless live is
explicitly selected and enabled.

The managed Gemini and OpenRouter endpoints are fixed server-side. A conflicting `base_url`
or environment endpoint override for either provider is rejected rather than allowing a
provider credential to be redirected to another host. Use the generic `openai` provider when a
custom compatible endpoint is genuinely required.

## 2. Configuration keys

| Key | Purpose | Default |
|---|---|---|
| `TRIBUNAL_PROVIDER` | `mock`, `gemini`, `openrouter` or `openai` | Public UI/demo uses `mock`; live resolution defaults to `gemini`. |
| `GEMINI_API_KEY` | Gemini server-side key | unset (required when `gemini` is live) |
| `GEMINI_MODEL` | Gemini model ID | unset (required when `gemini` is live) |
| `OPENROUTER_API_KEY` | OpenRouter server-side key | unset (required when `openrouter` is live) |
| `OPENROUTER_MODEL` | OpenRouter model ID | unset (required when `openrouter` is live) |
| `TRIBUNAL_BASE_URL` | Generic compatible endpoint (legacy variable) | unset (required for `openai`) |
| `TRIBUNAL_API_KEY` | Generic endpoint key (legacy variable) | unset (optional depending on endpoint) |
| `TRIBUNAL_MODEL` | Generic model ID (legacy variable) | unset (required for generic live) |
| `TRIBUNAL_MAX_TOKENS` | Output token ceiling | `1800` |
| `TRIBUNAL_REASONING_EFFORT` | Optional supported reasoning parameter | unset |
| `TRIBUNAL_REQUEST_TIMEOUT` | Provider HTTP timeout in seconds | `180` |
| `TRIBUNAL_MAX_HTTP_RETRIES` | Low-level HTTP retry count | `4` |
| `TRIBUNAL_LIVE_ENABLED` | Server-side live execution enable switch | `false` (must be explicitly configured) |
| `TRIBUNAL_ALLOWED_OPERATORS` | Comma-separated operator allow-list | unset (live denied) |
| `TRIBUNAL_OPERATOR_ID` | Trusted server-side operator identity | unset (live denied) |
| `TRIBUNAL_MAX_MODEL_CALLS` | Per-trial call budget | `60` (hard cap `500`) |
| `TRIBUNAL_MAX_RETRIES` | Validation retry ceiling | `2` (max `5`) |
| `TRIBUNAL_MAX_TRIAL_SECONDS` | Per-trial wall-clock ceiling | `900` |
| `TRIBUNAL_RATE_LIMIT_PER_MINUTE` | Process-local live starts per minute | `3` (max `60`) |
| `TRIBUNAL_MAX_CONCURRENT_TRIALS` | Process-local concurrent live trials | `1` (max `8`) |

Role-specific CLI overrides `--advocate-model`, `--judge-model` and `--grader-model` take
precedence over `--model`, but only within the currently selected provider. Selecting
`gemini` never falls back to `OPENROUTER_API_KEY`, and selecting `openrouter` never falls back
to `GEMINI_API_KEY`. Each provider reads only its own key/model variable pair.

## 3. Precedence and loading

Configuration resolution precedence is:

1. **Explicit call/CLI override** (`provider=`, `api_key=`, `model=`, `base_url=`, limits, etc.).
2. **Process environment variables**.
3. **Streamlit Secrets mapping** (server-side only, in the Streamlit runtime).
4. **Defaults**.

This precedence applies to the provider, provider key/model pair, token limit, timeout and
execution limits. Examples:

```sh
# Environment supplies Gemini, but explicit function arguments win.
GEMINI_API_KEY="replace-with-gemini-api-key" \
GEMINI_MODEL="example-gemini-model-replace-me" \
python -m tribunal run --provider gemini --out runs/local-trial

# Selecting OpenRouter uses only OPENROUTER_*; GEMINI_API_KEY is ignored.
TRIBUNAL_PROVIDER=openrouter \
OPENROUTER_API_KEY="replace-with-openrouter-api-key" \
OPENROUTER_MODEL="example-vendor/example-model-replace-me" \
python -m tribunal run --out runs/local-trial
```

**Local `.env`:** the CLI loads `.env` into the process environment only when the selected CLI
provider and `TRIBUNAL_PROVIDER` are not `mock`. Mock/offline commands never read `.env`.
Streamlit uses server-side Secrets and does not read `.env`. Copy `.env.example` to `.env` or
`.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` locally; both real files are
gitignored. Never commit real values.

**Streamlit Secrets:** use TOML syntax in `.streamlit/secrets.toml` locally or paste the same
keys into the app's Secrets settings. Only placeholder values are tracked in the example file.

```toml
TRIBUNAL_PROVIDER = "gemini"
TRIBUNAL_LIVE_ENABLED = "false"
GEMINI_API_KEY = "replace-with-gemini-api-key"
GEMINI_MODEL = "example-gemini-model-replace-me"
# Alternative: use only when selecting openrouter
# OPENROUTER_API_KEY = "replace-with-openrouter-api-key"
# OPENROUTER_MODEL = "example-vendor/example-model-replace-me"
TRIBUNAL_MAX_TOKENS = "1800"
TRIBUNAL_REQUEST_TIMEOUT = "180"
```

## 4. Switching providers without code changes

1. **Public demo:** set `TRIBUNAL_PROVIDER = "mock"` (or omit it in the UI); no key is needed.
2. **Gemini:** set `TRIBUNAL_PROVIDER = "gemini"`, `GEMINI_API_KEY`, `GEMINI_MODEL`, plus the
   server-side live enablement, operator allow-list and trusted operator identity described in
   [deployment.md](deployment.md). Enable live explicitly and confirm in the UI.
3. **OpenRouter:** change `TRIBUNAL_PROVIDER = "openrouter"`, set `OPENROUTER_API_KEY` and
   `OPENROUTER_MODEL`, and remove/leave unused Gemini values. No source edit; Gemini key is not
   sent. Remove `TRIBUNAL_REASONING_EFFORT` if set, because OpenRouter does not advertise that
   parameter in the registry.
4. **Generic compatible endpoint:** set `TRIBUNAL_PROVIDER = "openai"` plus
   `TRIBUNAL_BASE_URL`, `TRIBUNAL_MODEL` and, if required, `TRIBUNAL_API_KEY` (legacy variables
   preserved). Custom endpoints are allowed only for this provider.
5. **Shut off live execution:** set `TRIBUNAL_LIVE_ENABLED = "false"` and/or
   `TRIBUNAL_PROVIDER = "mock"` and restart/redeploy; no code change is required.

The effective provider appears in `LLMConfig.snapshot()` and provenance (`provider_config`),
with `execution_mode`, sanitized base URL, model, temperature, max tokens, reasoning effort and
timeout. API keys never appear in snapshots, representations, errors, reports or audit bundles.

## 5. Legacy compatibility

The pre-Turn-05 generic variables `TRIBUNAL_BASE_URL`, `TRIBUNAL_API_KEY`, `TRIBUNAL_MODEL`
remain supported for `TRIBUNAL_PROVIDER=openai`. If no provider is explicitly configured but a
legacy base URL/model is present and no Gemini configuration exists, resolution preserves the
legacy generic provider instead of silently sending those values to Gemini or OpenRouter.
Existing CLI `--provider openai` invocations remain valid. However, live execution still
requires the Turn 05 server-side live policy, so legacy automation must set
`TRIBUNAL_LIVE_ENABLED=true`, `TRIBUNAL_ALLOWED_OPERATORS`, `TRIBUNAL_OPERATOR_ID`, and for
`scripts/run_all.sh`, `ALLOW_LIVE=1`. Offline `--provider mock` remains credential-free.

## 6. Unsupported parameters and sanitized failures

Unsupported configuration fails explicitly before a request:

- `reasoning_effort` on a provider that does not support it returns `configuration_error`
  naming the parameter and provider (never a secret value).
- Unknown configuration parameter names passed to `LLMConfig.from_env` are rejected.
- A managed provider with a conflicting custom `base_url` is rejected.
- Missing required key/model variables return `configuration_error` naming the required key
  variable, not its value.
- Non-positive or out-of-range token/timeout/limit values are rejected with sanitized messages.
- Provider HTTP failures are reduced to sanitized status/category/host information; response
  bodies, authorization headers and keys are never persisted.

Missing or malformed server Secrets degrade safely in the UI to an unconfigured/disabled state
rather than exposing configuration values. Tokens and cost are only reported when the provider
returns usage; otherwise artifacts state unavailable rather than estimating.
