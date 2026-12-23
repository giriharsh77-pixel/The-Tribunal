# Build Turn 06 — Free live execution and UI corrections

Date: 23 December 2026

## Objective

Enable genuine public AI Tribunal execution through OpenRouter free models while
protecting paid API credits, and correct the UI controls and navigation. The
private authorized Gemini live path and the offline synthetic demonstration are
preserved.

## Scoped requirements

- Three execution modes: offline synthetic demonstration, public free-only live
  execution, private authorized live execution.
- Server-side configuration keys: `TRIBUNAL_PUBLIC_FREE_ENABLED`,
  `TRIBUNAL_PUBLIC_FREE_MODEL`, `TRIBUNAL_PUBLIC_MAX_CALLS`,
  `TRIBUNAL_PUBLIC_MAX_RETRIES`, `TRIBUNAL_PUBLIC_COOLDOWN_SECONDS`.
  Public free execution is disabled by default.
- Public free model selection: `openrouter/free` or an administrator-approved
  `vendor/model:free` ID; official OpenRouter endpoint only; no paid models,
  arbitrary endpoints, browser overrides, Gemini/generic OpenAI credential
  inheritance or automatic paid fallback.
- Quota management: explicit confirmation, one concurrent public trial per
  process, shared 15 outbound HTTP requests per 60 seconds across all
  concurrent agents, per-session cooldown (300 s default), bounded per-trial
  call budget (default 24), one HTTP attempt per invocation, bounded corrective
  retries (default 2) and a 300-second maximum trial duration.
- Readiness at render time and immediately before execution with statuses:
  `Ready`, `Configuration required`, `Temporarily unavailable`,
  `Quota exhausted`, `Trial already running`, `Confirmation required`.
- UI corrections: Start new trial resets the session and opens the Live
  Courtroom configuration; Explore evidence opens a dedicated evidence
  browser; evidence citation buttons resolve the underlying agreed fact;
  Research Lab experiment selection filters charts; private run button
  reflects backend readiness; prompts are concise without removing mandatory
  case-pack content.

## Test-first record

New coverage was added in `tests/test_turn06_public.py` before the
implementation existed:

- Red run: `10 failed in 1.34s` (import failure: `tribunal.public_free`
  did not exist yet).
- Green run after implementation: `10 passed in 3.69s`, then extended to
  `18 passed in 4.11s`.
- The legacy live-run-disabled test in
  `tests/test_turn05_readiness.py::test_ui_live_run_is_denied_before_client_creation_when_disabled`
  was updated because the task requires that an unusable selected live mode
  must not enable the run button. It now asserts the run button stays
  disabled and no client is created. The confirmation hook in
  `tests/test_turn04_app.py::test_live_execution_requires_explicit_confirmation`
  was updated to configure a usable private live mode so the confirmation
  behavior can still be observed.

## Implementation summary

New module: `tribunal/public_free.py`.

- `Settings.load` validates: enable flag `true`, `OPENROUTER_API_KEY`
  present, model `openrouter/free` or `vendor/model:free`, no
  `TRIBUNAL_BASE_URL` override, and integer bounds for
  `TRIBUNAL_PUBLIC_MAX_CALLS` (14–60), `TRIBUNAL_PUBLIC_MAX_RETRIES`
  (0–5) and `TRIBUNAL_PUBLIC_COOLDOWN_SECONDS` (1–86400). Defaults:
  max calls 24, max retries 2, cooldown 300, max trial seconds 300,
  max concurrent trials 1, request timeout 60.
- `PublicQuota` enforces one active trial lease, a shared 15 outbound HTTP
  requests per 60-second window across all concurrent agents, provider
  backoff from the `Retry-After` header (sanitized seconds) and per-trial
  call budget exhaustion (`call_limit_exceeded`).
- `PublicClient.complete` is the request boundary: it re-checks the model
  and target, reserves one quota request, and sends only
  `model`, `messages`, `temperature`, `max_tokens` and
  `provider: {allow_fallbacks: false, max_price: {prompt: 0,
  completion: 0, request: 0}}` to
  `https://openrouter.ai/api/v1/chat/completions` (host `openrouter.ai`,
  path `/api/v1/chat/completions`). No `models` routing parameter and no
  Gemini reasoning parameter is sent. HTTP attempts are bounded to one
  per invocation. Status 429 triggers backoff and a sanitized
  `public_quota` failure; other non-200, malformed JSON, empty or invalid
  completions raise sanitized `public_unavailable` errors. Response keys
  and the API key are redacted from persisted text; the responding model is
  recorded only when it matches a safe identifier pattern.
- `readiness` returns the required statuses; `public_trial` is the
  immediate pre-execution lease (settings, confirmation, cooldown,
  concurrency and request window).

UI/runtime changes:

- `tribunal/ui/courtroom.py`: the provider radio adds
  `Public free-only live`; a free-mode block shows the confirmation
  checkbox, readiness status, model/limit captions and the
  `Run free live Tribunal` button (disabled unless readiness is
  `Ready`). The private run button now also requires the selected live
  mode to be usable (authorized operator, live enabled, configured and a
  sufficient call budget); otherwise it stays disabled with an
  explanation.
- `tribunal/ui/state.py`: public trial execution (`provider="public_free"`)
  uses the `public_trial` lease and `PublicClient`; real event polling
  shows current agent/event/stage/attempt, completed advocate/judge
  counts, reserved invocations, outbound request count for public runs,
  remaining configured budget and elapsed seconds. Failure records are
  categorized into user-facing messages for quota, call budget and
  provider unavailability. A per-session cooldown is applied after each
  public trial. `mode_label`/`is_live_mode` handle the `public_free`
  result mode.
- `streamlit_app.py`, `tribunal/ui/dossier.py`, `tribunal/ui/arguments.py`:
  `Explore evidence` opens a dedicated evidence browser (agreed-fact
  selectbox plus resolved fact detail) instead of an empty arguments page;
  the browser flag is cleared when navigating away from Arguments.
- `tribunal/ui/components.py`, `tribunal/ui/arguments.py`,
  `tribunal/ui/chamber.py`: evidence citation buttons now resolve the
  exact underlying agreed fact and render the fact detail immediately
  under the clicked button.
- `tribunal/ui/research.py`: experiment view selector filters the
  synthetic demo and discovered saved artifacts; artifact display shows
  model selection and provider-reported models when available.
- `tribunal/audit.py`, `tribunal/pipeline.py`, `tribunal/provenance.py`,
  `tribunal/llm.py`: call-log records and provenance now include
  `requested_model`, `responding_model`, `model_selection`
  (`free_router` or `fixed_free`) and, where the client carries them,
  audit metrics (`model`, `model_selection`, `responding_models`,
  `outbound_requests`). `client_snapshot` records
  `execution_policy: public_free_only`, `requested_model` and
  `max_http_attempts: 1`. Prompt version is `turn-06-v1`; reviewer
  instructions were made concise (brief findings, compact reviewer
  responses) and advocate supplemental fields (tone, admissions,
  open_questions) are appended as compact JSON without removing mandatory
  case-pack content.
- `.streamlit/secrets.toml.example` documents the public free settings.

## Files changed

- Added: `tribunal/public_free.py`, `tests/test_turn06_public.py`,
  `docs/verification/turn-06.md`.
- Modified: `streamlit_app.py`, `tribunal/llm.py`, `tribunal/pipeline.py`,
  `tribunal/provenance.py`, `tribunal/audit.py`, `tribunal/prompts.py`,
  `tribunal/ui/state.py`, `tribunal/ui/courtroom.py`,
  `tribunal/ui/sidebar.py`, `tribunal/ui/dossier.py`,
  `tribunal/ui/arguments.py`, `tribunal/ui/chamber.py`,
  `tribunal/ui/components.py`, `tribunal/ui/research.py`,
  `tests/test_turn05_readiness.py`, `tests/test_turn04_app.py`,
  `README.md`, `CONTEXT.md`, `AUDIT_TRAIL.md`, `SPECIFICATION.md`,
  `docs/provider-configuration.md`, `docs/deployment.md`,
  `docs/requirements-traceability.md`, `.streamlit/secrets.toml.example`.

Historical `runs/` artifacts were not modified (SHA-256 comparison clean).

## Verification

See [turn-06 verification](turn-06.md). Offline suite: 164 passed
(146 baseline + 18 new Turn 06 tests). Ruff critical checks, mock batch
smoke and scripted desktop/mobile browser checks pass. Online
OpenRouter behavior remains unverified.
