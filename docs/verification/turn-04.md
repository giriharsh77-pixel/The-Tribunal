# Turn 04 verification — Premium Interactive Tribunal

[Development log](../development/turn-04.md) · [Requirements traceability](../requirements-traceability.md) · [Audit trail](../../AUDIT_TRAIL.md)

Verification date: 2026-12-22. Repository base at verification start: commit `d5a884c`
(`docs: define interactive courtroom and research dashboard acceptance criteria`), with Turn 04
changes uncommitted. Python 3.14.6; pytest 9.1.1; Streamlit 1.64.0; Plotly 6.5.0;
Playwright 1.62.0 with downloaded Chromium. No `.env` contents were read; no live provider
calls were made; no credentials, authorization headers or provider response bodies were read
into artifacts. No commit, push or deployment was performed.

## 1. Failing-first evidence (pre-implementation)

New regression modules were added before implementation:

- `tests/test_turn04_safeguards_ui.py` (8 test functions) failed at collection with
  `ModuleNotFoundError: No module named 'tribunal.safeguards'` (`/tmp/turn04_red.log`,
  `1 error in 0.45s`).
- `tests/test_turn04_app.py` (22 test functions) failed: `15 failed in 4.48s`
  (`/tmp/turn04_red_app.log`). Failures reflected the missing six-section UI/state keys
  (`KeyError: 'nav'`), missing sections and missing safeguards behavior.

No assertions were weakened to obtain green. Two newly written expectations were corrected
after implementation for accuracy (synthetic demo's performance summary has no `reviewed` field;
context prompt inspection targets Jon's selected recorded call):
`tests/test_turn04_app.py` then passed `22 passed in 8.87s`.

## 2. Final offline suite (green)

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
```

Observed final result: `95 passed in 16.04s`; rerun after final documentation edits (including trimming `CONTEXT.md` to satisfy its existing <200-line guard): `95 passed in 16.01s`. Coverage added by Turn 04 (30 tests):

| Module | Coverage |
|---|---|
| `tests/test_turn04_safeguards_ui.py` (8) | Minimum standard call count (14), bounded retry/server limits and env validation, explicit live confirmation, thread-safe call budget, pipeline call-limit failure persistence without reports, batch script explicit-provider guard (mock allowed, missing provider exit 2), agreed-fact lookup, research figure empty/legacy handling, provenance labels for live/mock/legacy/eval artifacts. |
| `tests/test_turn04_app.py` (22 via parametrization) | No-call startup; all six sections render; mock execution completes once with state/downloads persisting across reruns/navigation; live execution requires explicit provider + confirmation and never silently runs mock; four advocate outputs and three separate judge verdicts with no merged verdict; interactive evidence card resolution; Audit Inspector tabs/downloads; sanitized failed run (no `results.json`/`report.md`, no fake secret in ZIP); new trial resets state; dossier actions navigate without model calls; new trial resets live confirmation; explicit Research Lab synthetic demo and legacy/empty states; Audit Inspector context/call-log/downloads after run; failed-run ZIP omits completed artifacts/secrets; model text XSS escaping (`<img onerror>` rendered escaped). |

Named tests are in `tests/test_turn04_safeguards_ui.py` and `tests/test_turn04_app.py`; all
mock/scripted clients are injected via `monkeypatch` on `tribunal.llm.make_client` or direct
`MockClient` use. No test reads `.env` or contacts a model endpoint.

## 3. Offline mock CLI, batch and guard verification

All commands below ran in a fresh temporary directory
(`/private/var/folders/ft/nvmmb2255d33f0hl4hhbzs9w0000gn/T/tribunal-turn04-smoke.eCRhgD`) with
explicit `--provider mock`:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/runs"
RUN=$(ls -d "$TMP"/runs/2* | sort | head -n 1)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal stability --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal order --provider mock --run "$RUN" -n 2 --seed 0
PYTHONDONTWRITEBYTECODE=1 python -m tribunal ablation --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal persona --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal facts --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
OUT="$TMP/batch" N_RUNS=2 REPS=2 ABL=2 EXTRA="--provider mock" \
  PYTHONDONTWRITEBYTECODE=1 bash scripts/run_all.sh
```

Observed: every command exited 0. Case runs wrote `results.json`, `report.md`,
`call_log.jsonl`, `context.json`, `evidence_trace.json`, `isolation_report.json`,
`manifest.json` and `metrics.json`; `call_log.jsonl` had 14 records; manifest/metrics recorded
`execution_limits: {max_model_calls: 60, max_retries: 2, min_standard_model_calls: 14,
max_bounded_retries: 5}` and `model_calls_reserved: 14`; `isolation_report.json` contained
ISO-01–ISO-09. Evaluation reports retained the same-model grader warning and human-review
limitation. The batch produced two independent case runs, three experiment reports and two
evaluation reports.

Guard checks (no Python/model execution):

```sh
PYTHONDONTWRITEBYTECODE=1 bash scripts/run_all.sh   # without provider in EXTRA
OUT="$TMP/guard" N_RUNS=1 REPS=1 ABL=1 EXTRA="--provider openai" \
  PYTHONDONTWRITEBYTECODE=1 bash scripts/run_all.sh # without ALLOW_LIVE=1
```

Observed: both exited `2` before starting Python; messages stated an explicit `--provider` /
`ALLOW_LIVE=1` requirement and that no requests were sent. The guard output directory was not
created. The `EXTRA="--provider mock"` helper test in `tests/test_turn04_safeguards_ui.py`
directly exercises the shell script with a stubbed `python` in `PATH` and confirms mock
execution reaches Python without live access.

## 4. Historical artifact integrity

Pre-edit hashes were captured in `/tmp/turn03_runs_full_before.sha256` and
`/tmp/tribunal_runs_before.sha256` (137 files each).

```sh
shasum -a 256 -c /tmp/turn03_runs_full_before.sha256
shasum -a 256 -c /tmp/tribunal_runs_before.sha256
```

Observed exit code 0 before and after the mock smoke sequence and visual checks; 137/137 lines
reported `OK`, 0 failures for each snapshot. No historical `runs/` files were overwritten,
renamed or mass-edited.

## 5. Streamlit AppTest verification

`tests/test_turn04_app.py` uses `streamlit.testing.v1.AppTest` against `streamlit_app.py` with
offline mock/scripted clients. Key observed outcomes (all in `pytest` green run above):

- **Startup/navigation**: app starts without calling `llm.make_client`; all six navigation
  sections render with useful content or empty states.
- **Offline mock run**: one `llm.make_client("mock")` call; `trial_status == "completed"`;
  `result`, `trial_id`, `audit_artifacts` and non-empty `audit_bundle` persist in session state;
  reruns and section navigation make no additional model calls.
- **Live safeguards**: with live provider selected, `run_live` is disabled and no model call
  occurs until the explicit confirmation checkbox is checked; app code asserts confirmation;
  new trial resets confirmation and provider state without model calls.
- **Independent verdicts**: four advocate profiles and three judges present; judge verdicts
  remain separate text; no merged verdict/consensus value is produced or rendered.
- **Evidence**: clicking an evidence citation opens the exact agreed fact card (F1–F8 only).
- **Research Lab**: explicit mock demo produces six schema-v2 artifacts labelled synthetic/
  unreviewed, renders at least six Plotly chart elements (one per research kind) and a text/data
  expander per figure; missing/empty path shows explicit unavailable message and no charts;
  historical legacy directory shows legacy warning.
- **Audit Inspector**: eight tabs present; context call selection exposes sanitized prompt text
  containing `TRB-JS-001` and `You are Jon Snow`; all nine downloads exist after a completed
  run; failed run offers manifest/partial evidence but not results/report; failed ZIP contains
  no completed artifacts or fake secret.
- **Escaping**: injected `<img src=x onerror=alert(1)>` / `<b>unsafe</b>` model text appears
  only as escaped text.

## 6. Browser/visual verification (Playwright/Chromium, offline mock only)

Headless Chromium (Playwright 1.62.0) was launched against a locally running
`streamlit run streamlit_app.py --server.headless true --server.port 8765` server. The server
ran with offline mock actions only; no live provider was selected or invoked. Verification ran
at desktop `1440×1250` and mobile `390×844`; all six sections were opened via sidebar
navigation, arguments evidence toggle clicked, and the explicit **Run offline mock
demonstration** button clicked (never the live action). Screenshots and the scripted report were
saved under `/tmp/turn04-visual2/` (not in the repository).

Observed results (`/tmp/turn04-visual2/report.json`):

- No browser `pageerror` events on desktop or mobile.
- No horizontal overflow (`document.documentElement.scrollWidth == window.innerWidth`) in any
  checked section/state: desktop dossier, courtroom idle/completed, arguments, chamber,
  research initial/demo, audit; mobile dossier, sidebar open, courtroom idle/completed,
  arguments, chamber, research, audit. At mobile the collapsed sidebar initial state measured
  1px/offscreen, expanded to 300px on toggle, and collapsed back cleanly.
- Theme: `.stApp` background computed `rgb(11, 15, 20)`; page CSS background `#0B0F14`; dossier
  display heading uses serif stack (`"Iowan Old Style", "Palatino Linotype", Palatino, Georgia,
  serif`); sidebar/default controls, buttons, disabled states, progress track and tooltips
  styled with theme palette (tooltip computed background `rgb(21, 29, 39)`, text
  `rgb(243, 240, 232)`, max width 420px after fix).
- Research Lab rendered six titled Plotly figures after the synthetic demo (Stability,
  Ablation, Fact discipline, Order effect, Persona fidelity, Performance; 11 Streamlit Plotly
  container nodes observed in the DOM after reruns, six with visible figure titles). Audit
  Inspector Download centre exposed download buttons for completed artifacts (10 observed:
  sidebar audit ZIP plus nine per-artifact downloads).
- Manual inspection of selected desktop and mobile screenshots confirmed readable contrast,
  card layout and no clipped primary controls. This is not a full accessibility audit.

## 7. Remaining verification boundaries

- Live provider execution, live usage/cost capture, rate limiting, cloud auth and Secret
  Manager configuration were **not** exercised. No live calls or keys were used.
- Manual stage approval/editing, cross-session persistence, multi-user concurrency and
  assistant-rendered live research batches are not implemented.
- Screen-reader traversal and formal WCAG/axe checks were not run; responsive checks covered
  two viewport sizes and the six main sections.
- Deterministic checks cannot prove semantic support, prompt compliance, internal model
  independence or grader accuracy; same-model mock evaluations remain research observations,
  not ground truth.
