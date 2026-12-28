# Deployment guide — public demo and controlled live operation

[Specification](../SPECIFICATION.md) · [Context](../CONTEXT.md) · [Provider configuration](provider-configuration.md) · [Evaluation methodology](evaluation-methodology.md) · [Final verification](final-verification.md) · [Audit trail](../AUDIT_TRAIL.md)

This guide covers deployment of the Streamlit app and CLI. The supported public state is the
**offline synthetic demonstration**: zero provider credentials, zero provider calls and live
execution **disabled by default**. Paid live execution is a separate, explicitly authorized
operator state and is never enabled implicitly by choosing a provider in the UI.

## 1. Supported deployment modes

| Mode | Configuration | Provider calls | Intended use |
|---|---|---|---|
| Public demo (default) | `TRIBUNAL_PROVIDER=mock`, `TRIBUNAL_LIVE_ENABLED=false` (or unset) | Zero | Public Streamlit Community Cloud app, course demo, offline review |
| Controlled live (authorized operator only) | Explicit live provider + server-side key/model + `TRIBUNAL_LIVE_ENABLED=true` + allow-list + trusted operator identity | Paid, bounded | Private/authorized evaluation and recorded-trial generation |

The public app contains the complete six-section interface, the curated synthetic offline
demonstration, the honest empty recorded-trial replay registry, and the approved-source
Research Lab. It does not need any API key to start or render. Opening or navigating the UI
makes no model calls.

## 2. Streamlit Community Cloud — public demo deployment

1. Import this repository in Streamlit Community Cloud and select `streamlit_app.py` as the
   entry point. `requirements.txt` contains only the pinned runtime UI dependencies
   (`streamlit==1.64.0`, `plotly==6.5.0`) and stays Streamlit Cloud compatible.
2. Leave the app's Secrets settings without live credentials for public demo mode. If you
   create settings explicitly, start from the placeholder keys documented in
   [`.streamlit/secrets.toml.example`](../.streamlit/secrets.toml.example) and keep:
   - `TRIBUNAL_PROVIDER = "mock"`
   - `TRIBUNAL_LIVE_ENABLED = "false"` (or omit it; false is the default)
3. Do not commit `.streamlit/secrets.toml`, `.env`, keys, authorization headers or private
   provider responses. Both files are gitignored; only placeholder example files are tracked.
4. Confirm the deployed page has no errors, the Case Dossier loads first, and the Live Courtroom
   shows the offline synthetic demonstration. Selecting **Live provider** and confirming still
   produces a sanitized `live_execution_disabled` failure before any client is created.

The test suite and CI run with `TRIBUNAL_PROVIDER=mock` and `TRIBUNAL_LIVE_ENABLED=false`; no
provider credentials are present in CI and no `secrets.` expression is used in the workflow.

## 3. Streamlit Secrets and server-side settings

Configuration is resolved with **explicit call/CLI override > process environment > Streamlit
Secrets > default**. Streamlit Secrets are read only from the server-side Streamlit runtime
(`st.secrets`) as an opaque mapping; values are never rendered, persisted or placed in audit
snapshots. The full key reference is in [provider-configuration.md](provider-configuration.md).

Placeholder template (replace every value before use; never use these strings as credentials):

```toml
TRIBUNAL_PROVIDER = "gemini"          # mock (public demo) | gemini | openrouter | openai
TRIBUNAL_LIVE_ENABLED = "false"       # default disabled; only an authorized operator flips this
GEMINI_API_KEY = "replace-with-gemini-api-key"
GEMINI_MODEL = "example-gemini-model-replace-me"
OPENROUTER_API_KEY = "replace-with-openrouter-api-key"
OPENROUTER_MODEL = "example-vendor/example-model-replace-me"
TRIBUNAL_MAX_TOKENS = "1800"
TRIBUNAL_MAX_RETRIES = "2"
TRIBUNAL_MAX_MODEL_CALLS = "60"
TRIBUNAL_MAX_TRIAL_SECONDS = "900"
TRIBUNAL_RATE_LIMIT_PER_MINUTE = "3"
TRIBUNAL_MAX_CONCURRENT_TRIALS = "1"
TRIBUNAL_REQUEST_TIMEOUT = "180"
TRIBUNAL_ALLOWED_OPERATORS = "operator@example.com"
# Only inside a trusted authenticated operator wrapper/session:
# TRIBUNAL_OPERATOR_ID = "operator@example.com"
```

Only the selected provider's key/model are used. Switching provider never copies one
provider's credential to another.

## 4. Live execution safeguards

All of the following are enforced server-side, never from browser-submitted state:

- **Disabled by default:** `TRIBUNAL_LIVE_ENABLED` must be explicitly truthy (`true`, `1`, `yes`
  or `on`) or the UI/CLI returns `live_execution_disabled` before a provider client is created.
- **Allow-list:** `TRIBUNAL_ALLOWED_OPERATORS` must be configured and the server-supplied
  `TRIBUNAL_OPERATOR_ID` must match it after normalized case-insensitive comparison; otherwise
  `live_not_authorized` is returned before any provider call.
- **Authentication is rechecked at execution time**, not only when a control is rendered. The
  UI re-reads server configuration and operator identity immediately before client creation.
- **Explicit live confirmation:** the app requires the confirmation checkbox plus the enabled
  live run button (`confirm_live` / `run_live`). Unconfirmed live runs are rejected with
  `live_confirmation_required`; reset clears confirmation. CLI/batch execution explicitly
  selects a live provider, and `scripts/run_all.sh` additionally requires `ALLOW_LIVE=1`.
- **Per-trial call limits:** default `TRIBUNAL_MAX_MODEL_CALLS=60` (hard cap 500); a standard
  14-call trial fails closed with `call_limit_exceeded` if exhausted.
- **Bounded retries:** default `TRIBUNAL_MAX_RETRIES=2` (max 5).
- **Request timeout:** default `TRIBUNAL_REQUEST_TIMEOUT=180` seconds (max 600).
- **Trial wall-clock bound:** `TRIBUNAL_MAX_TRIAL_SECONDS` default 900 seconds.
- **Rate limit:** in-process sliding-window limiter, default 3 live trial starts per minute
  (`TRIBUNAL_RATE_LIMIT_PER_MINUTE`, max 60).
- **Concurrency limit:** default 1 simultaneous live trial (`TRIBUNAL_MAX_CONCURRENT_TRIALS`,
  max 8).
- **Duplicate-execution guard:** `_trial_in_progress` prevents a second click from starting an
  overlapping trial in the same session; state is per browser session.
- **Source/endpoint restrictions:** managed provider base URLs are fixed; custom endpoints
  require the generic `openai` provider; unsupported parameters fail explicitly.
- **Sanitized failures:** provider HTTP bodies, keys and authorization headers are never
  persisted; failed runs keep sanitized categories and withhold `results.json`/`report.md`.
- **Disclosure before spend:** the Live Courtroom shows the effective server-selected provider
  and model (or that configuration is incomplete), states that a standard trial makes at least
  14 model calls before retries and is subject to server caps, and warns that provider charges
  may apply. The app does not claim pricing, availability or cost estimates.

## 5. Honest limits of the safeguards

- **In-memory rate and concurrency limits are per process/worker only.** They reset on restart,
  are not shared across multiple Streamlit replicas, and are not a distributed shared-spending
  ledger. On a scaled deployment, each worker can allow its own quota.
- **No built-in user authentication.** Streamlit Community Cloud does not provide per-user
  login to this app and the app has no login screen. `TRIBUNAL_OPERATOR_ID` is trusted
  server-side configuration: if set in a shared deployment, every visitor shares that identity.
  Therefore **keep `TRIBUNAL_LIVE_ENABLED` false on any public deployment** unless an external
  authenticated access layer restricts who can reach the app and securely supplies the operator
  identity. Without that guarantee, the default-disabled policy is the only safe configuration.
- **No hard server-side spending ledger.** Provider-side quotas/budgets, a separate gateway, or
  a single-operator private deployment remain necessary for real spend control.
- **Deterministic redaction is pattern-based.** It removes known credential patterns but cannot
  prove arbitrary private text was removed; review fixtures manually before approval.
- **Session-scoped results.** UI trial artifacts are captured in browser session memory for
  inspection/download; they are not a durable public database. Historical `runs/` artifacts are
  read-only evidence and are never modified by the app.
- **No live deployment was performed in Turn 05.** No live call, credential or cloud settings
  were exercised; see [final-verification.md](final-verification.md).

## 6. Public OpenRouter free-only deployment (optional)

Public free execution is disabled by default and is a separate lane from the private Gemini
live provider. Two execution versions share the lane; everything else (case assets, profiles,
prompts, evidence rules, validation, review, output formats) is identical. Only the
participant model assignment differs. Deployment settings (Streamlit Secrets or environment):

```toml
# Version 1 (single_llm): one fixed vendor/model:free id plays all seven participants.
# Version 2 (multi_llm): seven distinct fixed vendor/model:free ids, one per participant.
# Replace every placeholder; do not invent live free-model IDs and do not use openrouter/free.
TRIBUNAL_PUBLIC_FREE_ENABLED = "true"
# TRIBUNAL_PUBLIC_SINGLE_MODEL = "replace-with-vendor/model:free"        # Version 1
# TRIBUNAL_PUBLIC_MODEL_JON = "replace-with-vendor/model:free"
# TRIBUNAL_PUBLIC_MODEL_TYRION = "replace-with-vendor/model:free"
# TRIBUNAL_PUBLIC_MODEL_DAENERYS = "replace-with-vendor/model:free"
# TRIBUNAL_PUBLIC_MODEL_GREY_WORM = "replace-with-vendor/model:free"
# TRIBUNAL_PUBLIC_MODEL_KANT = "replace-with-vendor/model:free"
# TRIBUNAL_PUBLIC_MODEL_MILL = "replace-with-vendor/model:free"
# TRIBUNAL_PUBLIC_MODEL_ARENDT = "replace-with-vendor/model:free"        # Version 2
# TRIBUNAL_PUBLIC_REVIEWER_MODEL = "replace-with-vendor/model:free"      # both versions
TRIBUNAL_PUBLIC_MAX_CALLS = "24"
TRIBUNAL_PUBLIC_MAX_RETRIES = "2"
TRIBUNAL_PUBLIC_COOLDOWN_SECONDS = "300"
TRIBUNAL_PUBLIC_REASONING_ENABLED = "true"
TRIBUNAL_PUBLIC_OMIT_REASONING_MODELS = "recursive/flint-v1.1:free"
TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS = '{"recursive/flint-v1.1:free":16384}'
OPENROUTER_API_KEY = "replace-with-openrouter-api-key"
```

Requirements and guarantees:

- Version 1 requires `TRIBUNAL_PUBLIC_SINGLE_MODEL`; Version 2 requires all seven
  `TRIBUNAL_PUBLIC_MODEL_*` keys. Rejected: `openrouter/free`, automatic routing selectors,
  wildcards, paid model identifiers, placeholders, malformed identifiers, arbitrary
  `TRIBUNAL_BASE_URL`, browser overrides, missing participant assignments, missing reviewer
  model, and canonically-duplicate Version 2 models. An incomplete Version 2 never disables a
  correct Version 1, and vice versa. No live free-model availability is invented.
- Only `vendor/model:free` IDs are accepted; paid models, arbitrary endpoints, browser
  overrides and cross-provider credential inheritance are rejected at configuration and at
  the outbound request boundary (official endpoint
  `https://openrouter.ai/api/v1/chat/completions` only; no `models` routing parameter and no
  Gemini reasoning parameters).
- One concurrent public trial per process, one shared trial lease serving all seven
  participant clients plus the reviewer client (quota is never multiplied by seven or eight),
  a shared 15 outbound HTTP requests per 60-seconds window, a per-session cooldown (300 s
  default), a per-trial call budget (default 24), one HTTP attempt per invocation, bounded
  corrective retries (default 2) and a 300-second maximum trial duration.
- 429 responses honor the provider `Retry-After` (sanitized seconds) and fail the run without
  automatic fallback; the failure audit is preserved and downloadable.
- Remaining provider quota is unknown unless the deployment exposes a reliable lookup;
  the UI states that explicitly.
- Private Gemini execution (`TRIBUNAL_LIVE_ENABLED`, operator allow-list) is unchanged.
- No live provider call, credential, commit, push or deployment was performed during
  development; public free execution remains offline-verified only.

Full key and boundary reference: [provider-configuration.md](provider-configuration.md).
Hybrid is not enabled by the free-only template. If explicitly authorized, configure matching
server-side paid settings for Kant, Mill and Arendt as documented there; visitors are not charged.

## 7. Controlled live operator setup (only with real access control)

1. Restrict access with an external authenticated layer or a private single-operator
   deployment. Confirm no untrusted visitor can reach the app.
2. Configure server-side secrets: select **one** provider, set that provider's key and model,
   set `TRIBUNAL_ALLOWED_OPERATORS` to the trusted operator identity, and set
   `TRIBUNAL_OPERATOR_ID` only from the trusted server/session layer.
3. Set `TRIBUNAL_LIVE_ENABLED=true`; tune call/rate/concurrency/timeout bounds for the expected
   workload. Set provider-side spending alarms/budgets outside this app.
4. Verify the UI discloses the effective provider/model and minimum 14-call warning, then test
   with a small authorized trial. Review sanitized call logs/audit artifacts.
5. To stop live execution immediately, set `TRIBUNAL_LIVE_ENABLED=false` or
   `TRIBUNAL_PROVIDER=mock` and restart/redeploy; no source change is needed.
6. To publish a completed live trial for replay, follow the human approval workflow in
   [`fixtures/recorded/README.md`](../fixtures/recorded/README.md). Do not register unapproved,
   synthetic, sanitized-incompletely or failed runs.

## 8. Verification commands

```sh
# Full offline suite (no network, no .env read)
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider

# Offline mock batch in a temporary directory
TMP=$(mktemp -d)
TRIBUNAL_PROVIDER=mock TRIBUNAL_LIVE_ENABLED=false \
  OUT="$TMP/runs" N_RUNS=1 REPS=2 ABL=2 EXTRA="--provider mock" ./scripts/run_all.sh
```

CI in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs those offline checks on
push and pull requests with Ubuntu, Python 3.14, least-privilege `contents: read`, no provider
credentials and no untrusted secret references. Action versions are pinned to major release
tags rather than commit SHAs; pin to reviewed SHAs in environments that require that policy.

## Turn 08A failure diagnostics

The operator-only diagnostic command makes exactly one public-free request only after
explicit authorization and is not a full Tribunal run:

```sh
python -m tribunal diagnose --mode connectivity --model vendor/model:free --confirm-live
python -m tribunal diagnose --mode advocate --model vendor/model:free --confirm-live
```

Do not run these commands during offline verification. They require the same server-side
OpenRouter configuration and explicit operator policy as live execution. Output is
sanitized and excludes provider response bodies, credentials, prompts and reasoning.
