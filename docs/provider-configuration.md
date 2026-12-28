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

## 6. Public free-only execution (optional)

Public free execution is a separate, narrowly scoped server-side lane. It is disabled by
default and never changes the default Gemini private live provider or the generic live
provider. It requires the server-side `OPENROUTER_API_KEY` (reused from the private
OpenRouter lane) and never inherits `GEMINI_API_KEY`, generic OpenAI credentials,
`TRIBUNAL_BASE_URL` or private operator settings.

Two execution versions share the lane; everything else (case facts, profiles, prompts,
evidence rules, validation, review, output formats) is identical. Only the participant model
assignment differs:

* **Version 1 (`single_llm`):** one explicitly configured fixed `vendor/model:free` identifier
  (`TRIBUNAL_PUBLIC_SINGLE_MODEL`) plays all seven participants.
* **Version 2 (`multi_llm`):** seven explicitly configured, distinct, fixed
  `vendor/model:free` identifiers, one per participant
  (`TRIBUNAL_PUBLIC_MODEL_JON/TYRION/DAENERYS/GREY_WORM/KANT/MILL/ARENDT`).

The auxiliary reviewer model (`TRIBUNAL_PUBLIC_REVIEWER_MODEL`) is explicit, fixed and
identical in both versions; it may reuse a participant model but is never an eighth
participant.

Configuration keys (all server-side, via environment or Streamlit Secrets):

| Key | Purpose | Default |
|---|---|---|
| `TRIBUNAL_PUBLIC_FREE_ENABLED` | Enables the public free lane (`true` required) | unset (disabled) |
| `TRIBUNAL_PUBLIC_SINGLE_MODEL` | Version 1: one fixed `vendor/model:free` for all seven participants | unset (required for `single_llm`) |
| `TRIBUNAL_PUBLIC_MODEL_JON` | Version 2: Jon Snow's fixed `vendor/model:free` | unset (required for `multi_llm`) |
| `TRIBUNAL_PUBLIC_MODEL_TYRION` | Version 2: Tyrion Lannister's fixed `vendor/model:free` | unset (required for `multi_llm`) |
| `TRIBUNAL_PUBLIC_MODEL_DAENERYS` | Version 2: Daenerys Targaryen's fixed `vendor/model:free` | unset (required for `multi_llm`) |
| `TRIBUNAL_PUBLIC_MODEL_GREY_WORM` | Version 2: Grey Worm's fixed `vendor/model:free` | unset (required for `multi_llm`) |
| `TRIBUNAL_PUBLIC_MODEL_KANT` | Version 2: Judge A (Kant)'s fixed `vendor/model:free` | unset (required for `multi_llm`) |
| `TRIBUNAL_PUBLIC_MODEL_MILL` | Version 2: Judge B (Mill)'s fixed `vendor/model:free` | unset (required for `multi_llm`) |
| `TRIBUNAL_PUBLIC_MODEL_ARENDT` | Version 2: Judge C (Arendt)'s fixed `vendor/model:free` | unset (required for `multi_llm`) |
| `TRIBUNAL_PUBLIC_REVIEWER_MODEL` | Reviewer model, explicit and identical in both versions | unset (required for both versions) |
| `TRIBUNAL_PUBLIC_MAX_CALLS` | Per-trial model-call budget (bounded to 14–60) | `24` |
| `TRIBUNAL_PUBLIC_MAX_RETRIES` | Bounded corrective retries (0–5) | `2` |
| `TRIBUNAL_PUBLIC_COOLDOWN_SECONDS` | Per-session cooldown after a trial (1–86400) | `300` |
| `TRIBUNAL_PUBLIC_REASONING_ENABLED` | Include optional reasoning when true | unset |
| `TRIBUNAL_PUBLIC_OMIT_REASONING_MODELS` | Comma-separated model IDs that omit reasoning | unset |
| `TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS` | JSON mapping of fixed free model IDs to token ceilings | unset; global `8192` |

Rejections at the configuration boundary: the enable flag must be `true`; the key must be
present; each configured model must match `vendor/model:free` (never `openrouter/free`, an
automatic router such as `auto`/`default`/`latest`/`*`, a wildcard, a paid model identifier, a
placeholder, or a malformed identifier); any conflicting `TRIBUNAL_BASE_URL` is rejected; limit
values must be integers within range. Duplicate underlying model identities (including
canonically-equivalent spellings such as `:free` variants or documented aliases) are rejected
in Version 2. Missing participant assignments or a missing reviewer model are rejected. An
incomplete Version 2 never disables a correctly configured Version 1, and vice versa. No live
free-model availability is invented; examples use placeholders only.

Rejections at the outbound request boundary: the request goes only to
`https://openrouter.ai/api/v1/chat/completions` (host `openrouter.ai`, path
`/api/v1/chat/completions`); the payload contains only `model`, `messages`, `temperature`,
`max_tokens` and `provider` (with `allow_fallbacks: false` and zero `max_price`); no
`models` routing parameter and no Gemini-specific reasoning parameters are sent. Paid
models, arbitrary endpoints, browser overrides and cross-provider credential inheritance are
rejected; there is no automatic fallback to Gemini, a paid OpenRouter model or another
provider. HTTP attempts are bounded to one per invocation, and 429 responses trigger a
server-side backoff from the `Retry-After` header (sanitized seconds) without consuming
another attempt.

Quota behavior (in-memory, process-local; resets on restart and is not shared across
instances): one concurrent public trial per process, one shared trial lease serving all seven
participant clients plus the reviewer client (quota is never multiplied by seven or eight), a
shared 15 outbound HTTP requests per 60-second window, a per-session cooldown after each trial,
a per-trial call budget, a 300-second maximum trial duration, and bounded corrective retries.
`quota.reserve` is atomic under a lock; leases are released on success, failure, timeout,
validation exhaustion and exception. Remaining provider quota is unknown unless the deployment
exposes a reliable lookup.

Readiness statuses: `Ready`, `Configuration required`, `Temporarily unavailable`,
`Quota exhausted`, `Trial already running`, `Confirmation required`, plus identity-based
states (`identity mismatch`, `identity unverified`). Readiness is version-aware
(`single_llm` and `multi_llm` assessed independently), makes zero network calls, is checked
when controls render and again immediately before execution, and never falsely claims provider
availability.

Model identity verification: call-log records store `requested_model`, the client-selected
model (`model_selection`: `free_router` or `fixed_free`) and the provider-reported
`responding_model` when the response contains one; invalid or suspicious model strings are
redacted and omitted. Requested vs responding identity is canonicalized per call and aggregated
as `VERIFIED`, `UNVERIFIED`, `FAILED` or `NOT_APPLICABLE`; a missing responding model never
produces `VERIFIED`, mock/curated clients report `NOT_APPLICABLE`, and reviewer identity is
tracked separately.

## 6A. Controlled public hybrid (optional, disabled by default)

Hybrid mode is a server-only Version 2 opt-in. The immutable paid judge mapping is
`kant=openai/gpt-4.1-mini`, `mill=openai/gpt-4.1-nano`,
`arendt=google/gemma-4-31b-it`; Version 1 remains entirely free-only. Configure matching
`TRIBUNAL_PUBLIC_MODEL_*` and `TRIBUNAL_PUBLIC_PAID_MODEL_*` settings with caps of 2 calls
per judge, 6 paid calls per trial, 4096 output tokens, 16000 input tokens and $0.50. Reservations
use reference pricing of $0.40/M input and $1.60/M output and reject oversized input before
dispatch. Durable cross-replica accounting is unavailable; this limitation is explicit.

## 7. Unsupported parameters and sanitized failures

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

## Turn 08A public-free reliability settings

Optional server-side settings are validated and conservative by default:

- `TRIBUNAL_PUBLIC_MAX_TOKENS` — default 4096, range 1–16384.
- `TRIBUNAL_PUBLIC_REQUEST_TIMEOUT_SECONDS` — default 60, range 1–120.
- `TRIBUNAL_PUBLIC_TRIAL_TIMEOUT_SECONDS` — default 300, range 1–600.

These settings do not disable call ceilings, rate limits, cooldowns, concurrency limits,
zero-price enforcement, or fixed free-model validation. They never cause automatic paid
fallback or routing.

The diagnostic command requires `--confirm-live` before loading public configuration or
constructing a client. It accepts only the fixed free model configured for the public lane;
there is no paid fallback or automatic routing.

## Turn 08B structured output and reasoning

Optional public-lane settings:

- `TRIBUNAL_PUBLIC_JSON_MODE=true` requests OpenRouter `response_format: {"type":"json_object"}`.
- `TRIBUNAL_PUBLIC_REASONING_ENABLED=false` explicitly disables reasoning for compatible
  models; unset omits the reasoning parameter. `true` explicitly enables it.

These parameters are sent only when configured, preserving compatibility for models that do
not support them. They do not expose reasoning content or weaken schema validation.
Diagnostic overrides are available with `--json-mode`, `--reasoning on|off`, and
`--max-tokens N`.

Turn 08C correction: `TRIBUNAL_PUBLIC_REASONING_ENABLED` and `TRIBUNAL_PUBLIC_JSON_MODE`
are resolved with their full prefixed names from environment or Streamlit Secrets. The
serialized request is inspected by regression tests; unprefixed variables are not required.
