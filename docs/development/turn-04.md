# Build Turn 04 — Premium Interactive Tribunal

## Objective

Transform the existing standard-library Python + Streamlit Tribunal into a professional,
interactive and evidence-driven courtroom/research application without rewriting backend
correctness logic, weakening review gates, merging verdicts or adding a new web framework.

## Scope delivered

1. **Live-execution safeguards**
   - `tribunal/safeguards.py` defines `MIN_STANDARD_MODEL_CALLS = 14`,
     `MAX_BOUNDED_RETRIES = 5`, `DEFAULT_MAX_RETRIES = 2`, `DEFAULT_MAX_MODEL_CALLS = 60` and
     `MAX_MODEL_CALLS_HARD_CAP = 500`. `ExecutionLimits.from_env()` reads
     `TRIBUNAL_MAX_RETRIES` / `TRIBUNAL_MAX_MODEL_CALLS`; invalid values are reported explicitly.
   - `CallBudget` caps reservations across the process/trial, including review/retry calls.
     `tribunal/pipeline.py` validates limits/bounds, reserves budget before each provider
     invocation, persists `call_limit_exceeded` failures with sanitized partial audit evidence,
     and never writes `results.json` or `report.md` for failed/incomplete cases.
   - `tribunal/audit.py` records execution limits and reserved call counts in metrics/manifest
     (`execution_limits`, `model_calls_reserved`) and exposes the failure category.
   - The UI shows the minimum 14-call standard trial before retries and the server caps on
     Live Courtroom. Live execution requires selecting the live provider **and** checking a
     separate confirmation box; `execute_trial` additionally re-checks confirmation in code.
   - `scripts/run_all.sh` refuses to run without an explicit `--provider mock` or
     `--provider openai` in `EXTRA` (exit 2 before Python starts); live batch execution also
     requires `ALLOW_LIVE=1` (exit 2 otherwise).
   - Mock mode never calls `llm.make_client` from Research Lab; never silently substitutes mock
     output for a failed live run.

2. **Six-section interactive UI (`tribunal/ui/`)**
   - `theme.py`: fixed palette (`#0B0F14`, `#101720`, `#151D27`, `#C9A76A`, `#F3F0E8`,
     `#A6B1C1`, `#739BD0`, `#D27B77`, `#4DBA91`, `#D6A956`), serif display headings, sans-serif
     body, responsive rules, visible focus styles, dark header/sidebar/tooltip styling.
   - `components.py`: escaped dynamic HTML helpers (`esc`), badges, cards, status pills, empty
     states, fact/citation renderers. No unsafe model-text HTML.
   - `state.py`: session defaults, pending-navigation helper, call-limit lookup, audit artifact
     capture, `execute_trial`, `reset_trial`, session-safe JSON/call-log helpers.
   - `sidebar.py`: identity, case ID, current mode, trial status, trial ID when available,
     navigation radio, "Start new trial" action, audit ZIP download when available, and an
     explicit note that new trial clears only this session.
   - `dossier.py`: TRB-JS-001 identity, defendant/deceased, exact charge-sheet question,
     moral/political scope, decision-time rule, F1–F8 expandable cards, six open questions,
     seven participants grouped by role, three frameworks/book references and three actions
     (Explore evidence → Arguments with selected fact, Run offline mock demonstration → mock
     trial, Configure live Tribunal → live provider selection without calling a model).
   - `courtroom.py`: four advocate cards and three judge cards, real `on_event` progress
     callbacks, statuses (Waiting/Generating/Validating/Under review/Revising/Completed/Failed),
     actual agent/stage/attempt/review/duration/validation details, completed-stage progress,
     judges waiting for advocate reviews, sanitized errors, downloads after completed or failed
     runs. Live button is disabled until live provider + confirmation; mock button is explicit
     and labelled offline.
   - `arguments.py`: defense (Jon, Tyrion) vs prosecution (Daenerys, Grey Worm), position,
     exactly three points, evidence IDs, strongest opposing argument, response, doubt, closing
     and actual word count. Evidence references open the original agreed fact card via
     `evidence_fact` (F1–F8 only). Optional side-by-side opposing comparison view; labels shown
     only where metadata/citations exist.
   - `chamber.py`: three separate independent panels (Judge A Kant — Duty and Right;
     Judge B Mill — Harm and Liberty; Judge C Arendt — Power and Responsibility) with verdict,
     main principle, reasons, evidence citations, strongest objection, answer, doubt and
     sources. Balanced JUSTIFIED/NOT JUSTIFIED styling and uncertainty comparison only; no
     combined verdict, majority, winner, guilt indicator or consensus recommendation.
   - `research.py`: Plotly dashboard reading actual schema-v2 artifacts for stability, order
     effect, ablation, persona fidelity, fact discipline and performance; explicit
     unavailable/legacy states; `artifact_label` derives mock/live/reviewed status only from
     recorded metadata (including nested evaluator provenance and sibling/current manifest
     context); no fabricated metrics. `build_mock_demo()` is an explicit opt-in that runs the
     offline `MockClient` pipeline and experiments in a temporary directory and labels output
     "synthetic mock demonstration"; it does not use `llm.make_client` or touch saved runs.
     Discovery treats historical `runs/` as read-only/legacy and works in a fresh checkout with
     no `runs/` directory.
   - `audit_inspector.py`: eight tabs — Execution overview, Context inspector, Call log,
     Isolation checks, Evidence explorer, Validation & retries, Manifest, Download centre.
     Sanitized prompts/hashes/config/stage can be inspected per recorded call; call log is
     searchable/filterable; ISO-01–ISO-09 checks with limitations; F1–F8 explorer with
     referencing agents/points/reasons and validity distinct from unverified support; downloads
     offered only for genuinely existing artifacts (audit ZIP, report, results, context, call
     log, evidence trace, isolation report, metrics, manifest). Failed runs expose sanitized
     partial evidence without completed-report downloads.
   - `streamlit_app.py` is a thin coordinator. Pending navigation is applied before sidebar
     widgets are created to avoid Streamlit widget-instantiation errors. `execute()` remains as
     a compatibility wrapper around `execute_trial`. `.streamlit/config.toml` sets the dark
     palette and disables usage-stat gathering; `.streamlit/secrets.toml` stays gitignored.

3. **Dependencies**
   - `requirements.txt` pins `streamlit==1.64.0` and `plotly==6.5.0`. CLI/runtime modules keep
     using the standard library only; pytest remains the test dependency.

## Files created or modified

Modified: `requirements.txt`, `scripts/run_all.sh`, `streamlit_app.py`,
`tribunal/audit.py`, `tribunal/pipeline.py`.

Created: `tribunal/safeguards.py`, `tribunal/ui/__init__.py`, `tribunal/ui/theme.py`,
`tribunal/ui/components.py`, `tribunal/ui/state.py`, `tribunal/ui/sidebar.py`,
`tribunal/ui/dossier.py`, `tribunal/ui/courtroom.py`, `tribunal/ui/arguments.py`,
`tribunal/ui/chamber.py`, `tribunal/ui/research.py`, `tribunal/ui/audit_inspector.py`,
`.streamlit/config.toml`, `tests/test_turn04_safeguards_ui.py`, `tests/test_turn04_app.py`,
`docs/development/turn-04.md`, `docs/verification/turn-04.md`.

Documentation updated: `README.md`, `CONTEXT.md`, `SPECIFICATION.md` (TRB-12 and TRB-18–TRB-24
status), `AUDIT_TRAIL.md`, `docs/requirements-traceability.md`.

Historical `runs/` artifacts were not modified. No commit, push or deployment was made.

## Failing-first evidence and test corrections

New tests were added before implementation:

- `tests/test_turn04_safeguards_ui.py` (8 functions) failed at collection with
  `ModuleNotFoundError: No module named 'tribunal.safeguards'` (`/tmp/turn04_red.log`).
- `tests/test_turn04_app.py` (22 functions) produced `15 failed in 4.48s`
  (`/tmp/turn04_red_app.log`) because the six-section UI, keys and safeguards did not exist
  (`KeyError: 'nav'`, missing sections/state behavior). Five initial AppTest scenarios passed
  against the legacy app (including startup/no-call) before implementation.

Two later fixture expectations in the new tests were corrected after implementation; no
requirement was weakened:

1. Research Lab synthetic demo: `build_mock_demo()` returns six schema-v2 artifacts, but the
   performance summary is an aggregate without its own `reviewed` field, so the test asserts
   `reviewed is False` only for the five experiment/evaluation artifacts.
2. Audit Inspector context test: prompts are shown for a selected call in `context.json`; the
   test now selects Jon's recorded advocate call via `audit_context_call` instead of assuming
   any default code block contains that prompt.

## Final offline verification

- Full suite: `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider` →
  `95 passed in 16.04s` (65 pre-existing + 30 Turn 04); final rerun after documentation edits: `95 passed in 16.01s`.
- Mock CLI + batch smoke in a temporary directory with explicit `--provider mock`; all six
  steps exit 0. Batch guard without provider exits 2 before Python; live-guard without
  `ALLOW_LIVE=1` exits 2 before Python and creates no output directory.
- Historical `runs/` SHA-256 snapshots (137 files) verify OK before and after smoke tests and
  visual checks.
- Streamlit/Playwright visual verification at desktop 1440×1250 and mobile 390×844: all six
  sections rendered, no horizontal overflow in any checked state, no browser page errors,
  tooltip/disabled/progress styling verified, offline mock run and interactions verified.
  Screenshots were written only under `/tmp/turn04-visual2/`.

## Remaining limitations

- No live provider calls were made; live streaming behavior, provider latency/usage and UI
  live execution remain unverified offline.
- Interactive workflow uses the existing automatic validation/review/retry gates; there is no
  manual per-draft editor or operator approve/reject stage.
- Research Lab reads compatible saved artifacts and runs one explicit synthetic mock demo;
  there are no UI controls to launch expensive live experiment batches or compare live
  performance beyond recorded artifacts. Performance timing shown is wall-clock/recorded data
  only. Same-model evaluations are flagged, never treated as ground truth.
- Audit ZIP/inspector downloads are generated in the browser session or on disk; there is no
  authentication, per-user rate limiting, cloud secret-store setup or persistent storage.
- Deterministic redaction is pattern-based; semantic truth, internal model independence and
  grader accuracy remain unverified. Accessibility was checked manually/by scripted viewport
  and DOM checks, not a full screen-reader or axe-core WCAG audit.
- `.streamlit/config.toml` was added as an uncommitted new file; historical artifacts remain
  untouched and uncommitted.
