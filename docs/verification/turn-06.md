# Turn 06 verification

Date: 23 December 2026

Scope: offline test suite, critical Ruff checks, mock batch smoke, historical
artifact integrity and scripted desktop/mobile browser checks of the Streamlit
UI. No live provider call, real credential, deployment, commit or push was
performed.

## Commands and results

Offline suite (clean environment, mock live disabled):

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
```

Result: `164 passed in 52.46s` (146 baseline tests plus 18 new
Turn 06 tests in `tests/test_turn06_public.py`).

Red-first evidence for the new tests (before `tribunal/public_free.py`
existed):

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/test_turn06_public.py
```

Result: `10 failed in 1.34s` (import failure).

Green targeted run:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/test_turn06_public.py
```

Result: `18 passed in 4.11s`.

Critical lint (same selection as CI):

```sh
python -m ruff check --select E9,F63,F7,F82 tribunal tests streamlit_app.py
```

Result: `All checks passed!`.

Offline mock batch smoke (temporary output directory):

```sh
OUT="$TMP/runs" N_RUNS=2 REPS=2 ABL=2 EXTRA="--provider mock" bash scripts/run_all.sh
```

Result: exit `0`; run, experiment and eval reports generated.

Historical artifact integrity:

```sh
find runs -type f -print0 | sort -z | xargs -0 shasum -a 256
```

Comparison against the pre-turn baseline: all historical `runs/` files
unchanged (SHA-256 comparison clean).

Streamlit AppTest: part of the offline suite (six-section navigation,
public free readiness, evidence browser, research filter, audit tabs and
downloads).

Streamlit server + Playwright (Chromium, desktop 1440×1000 and mobile
390×844):

- Start new trial resets the session and navigates to the Live Courtroom
  execution configuration; no model call is made.
- With the public free mode selected but unconfigured, the free run
  button is disabled and the UI shows `Configuration required`; no
  requests are made.
- Explore evidence opens the evidence browser; the agreed fact detail is
  shown; Return to arguments returns to the arguments view.
- Run offline synthetic demonstration completes the curated mock trial
  (`Three points` content observed).
- Evidence citation buttons (for example `F1`) resolve the underlying
  agreed fact immediately.
- Audit Inspector exposes 8 tabs; all tabs render; the audit bundle ZIP
  download contains `results.json`.

## Button-by-button verification

| Control | Expected behavior | Verified |
|---|---|---|
| Sidebar `Start new trial` | Resets the session trial state, opens the Live Courtroom configuration; no model call | Playwright desktop/mobile; `tests/test_turn06_public.py::test_start_new_opens_configuration` |
| Live Courtroom provider radio `Public free-only live` | Shows public free-only configuration/readiness controls; `Run free live Tribunal` disabled unless readiness is `Ready` and confirmation is given | Playwright; `tests/test_turn06_public.py::test_public_readiness`, `test_public_ui_http_and_bundle` |
| `Confirm use of public OpenRouter free requests` | Required before the free run; without it readiness is `Confirmation required` | AppTest |
| `Run free live Tribunal` | Disabled unless readiness is `Ready`; executes only genuine OpenRouter free requests with the free-only request boundary (mocked HTTP in tests) | AppTest with mocked HTTP (`200` and `429`) |
| `Run live Tribunal` | Disabled when the selected private live mode is unusable (no authorized operator/live enablement/configured provider); enabled only when usable and confirmed | Updated `tests/test_turn05_readiness.py::test_ui_live_run_is_denied_before_client_creation_when_disabled` |
| `Run offline synthetic demonstration` | Executes the curated mock trial once; navigates to the Live Courtroom | Playwright; existing mock tests |
| `Explore evidence` (Dossier) | Opens the dedicated evidence browser on Arguments | Playwright; `tests/test_turn06_public.py::test_evidence_view_and_research_filter` |
| Evidence browser fact select and `Return to arguments` | Shows the selected agreed fact; returns to the arguments view | Playwright; AppTest |
| Evidence citation buttons (Arguments, admissions, open questions; Judicial Chamber reasons/questions) | Resolve the exact underlying agreed fact and show its detail immediately | Playwright (`F1`); existing citation tests |
| `Inspect arguments` nav | Shows the four independent advocate records | Existing AppTest navigation tests |
| `Inspect judicial chamber` nav | Shows the three separate judge verdicts | Existing AppTest navigation tests |
| Research Lab experiment view selector | Filters the displayed experiments and charts | `tests/test_turn06_public.py::test_evidence_view_and_research_filter` |
| Audit Inspector tabs | Eight tabs; each renders; audit bundle ZIP download available after a run | Playwright (8 tabs, ZIP contains `results.json`) |
| Recorded Tribunal replay (Live Courtroom) | Honest empty state: no approved recorded trials registered | Existing replay tests |

## Actual test results

- Full offline suite: `164 passed in 50.46s`.
- New Turn 06 tests: `18 passed in 4.11s`.
- Red-first run of the new tests: `10 failed in 1.34s`.
- Critical Ruff: `All checks passed!`.
- Offline mock batch smoke: exit `0`.
- Historical `runs/` SHA-256 comparison: unchanged.

## Security and secret handling (verified offline)

- Synthetic keys only (`fake-public-only`, `fake-gemini`); no `.env` read.
- Outbound public request uses only `Authorization: Bearer <OPENROUTER_API_KEY>`;
  Gemini credentials are not inherited (asserted in tests).
- API key and invalid model strings are redacted from persisted text; audit
  artifacts contain no key (asserted in `test_public_ui_http_and_bundle`).
- Paid model IDs, arbitrary endpoints and unapproved limits are rejected at
  the configuration boundary; no paid fallback is configured in outbound
  payloads (`allow_fallbacks: false`, zero `max_price`).

## Online verification still required

- A real Streamlit Cloud deployment with the public free Secrets template.
- A genuine OpenRouter free request (requested vs responding model,
  provider availability, usage reporting).
- Live 429/timeout/malformed/empty response handling against the real
  provider.
- Real desktop/mobile cloud deployment checks (the local Playwright checks
  used a local headless server).

## Remaining limitations

- Public quota counters are in-memory and process-local; they reset on
  restart and are not shared across multiple app instances. Remaining
  provider quota is unknown unless the deployment exposes a reliable
  lookup.
- The trial-level minimum is 14 model calls; a standard mock-backed public
  trial makes 14 outbound requests; corrections or retries can exceed the
  shared 15 requests per 60 seconds window and then fail with a quota
  error (by design).
- Live mid-run progress rendering relies on Streamlit rerun support;
  the polling loop reports real event data only.
- Deterministic redaction is pattern-based; it cannot prove arbitrary
  private text removal.
- No approved recorded live fixture exists; the recorded replay state
  remains an honest empty state.
- Prompt version is `turn-06-v1`; live free-model output quality and
  semantic review accuracy remain unmeasured.
