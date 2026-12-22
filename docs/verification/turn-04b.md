# Turn 04B verification — Demonstration quality and UI refinement

[Development log](../development/turn-04b.md) · [Case-pack compliance](../case-pack-compliance.md) · [Requirements traceability](../requirements-traceability.md) · [Audit trail](../../AUDIT_TRAIL.md)

Verification date: 2026-12-22. Base commit: `f53101f` (frontend review findings) on top of
Turn 04 implementation commit `e69dcf9`; changes remain uncommitted. Environment: Python 3.14.6,
pytest 9.1.1, Streamlit 1.64.0, Plotly 6.5.0, Playwright installed with Chromium. No `.env`
contents were read; no credentials/headers/provider bodies were inspected; no live provider
calls, commit, push or deployment were made.

## 1. Failing-first evidence (pre-implementation)

New regression tests were written before the implementation:

- `tests/test_turn04b_refinement.py` (8 test functions): before `tribunal/demo.py`,
  `tribunal/recorded.py` and `docs/case-pack-compliance.md` existed, ran
  `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/test_turn04b_refinement.py`
  → `8 failed in 0.32s` (`/tmp/turn04b_red_refinement.log`). Failures were missing modules and
  missing compliance document; the curated/schema subset then passed after implementation.
- `tests/test_turn04b_ui_security.py` (11 test functions): initial collection failed because
  `FACT_TITLES` did not exist in `tribunal/facts.py` yet; after UI updates all 11 passed.

No existing assertion was weakened. Two legacy Research Lab tests in `tests/test_turn04_app.py`
were updated to control the approved source list via monkeypatched
`research_sources.approved_sources` and the new `research_source` selectbox (because the
unrestricted `research_path` input was intentionally removed), preserving their legacy/demo/
missing-directory assertions.

## 2. Final offline suite (green)

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
```

Observed: `114 passed in 35.47s` (95 pre-existing baseline + 8 refinement + 11 UI/security
tests). Rerun after final documentation edits: `114 passed in 36.65s`. Targeted runs during
implementation: `8 passed` for `tests/test_turn04b_refinement.py` and `11 passed in 10.86s`
for `tests/test_turn04b_ui_security.py`.

New coverage:

| Module | Count | Coverage |
|---|---|---|
| `tests/test_turn04b_refinement.py` | 8 | Curated client separation from lightweight `MockClient`; advocate positions/3 points/≤120-word closings/all mandatory admission terms/six open questions/tones/zero validation warnings; judge separate verdicts/≥3 reasons/five assigned questions/limits/no slogan; F1–F8 citation coverage and honest zero-call/cost/token provenance; optional schema fields backward-compatible and malformed values rejected; approved recorded fixture gating/tamper/mock rejection/default empty index; case-pack compliance document matrix. |
| `tests/test_turn04b_ui_security.py` | 11 | Homepage question-first order, four metrics, actions below question, no duplicate Case ID/decision-time wording, evidence restrictions retained; descriptive fact titles preserve original text and every citation resolves its fact; curated demo synthetic labels and mandatory admissions/questions; replay empty state with no model calls and approved fixture rendering without absolute paths; Research Lab has no `research_path` input and uses approved source selectbox; discovery containment/symlink/size/depth bounds and no absolute paths; friendly research metadata, separate synthetic demo and charts; courtroom hides idle metrics, shows validation/review/accents after run; empty Arguments/Chamber/Audit direct demo buttons execute once; concise no-model-call guidance. |

## 3. Offline mock CLI, batch and provenance verification

Commands ran in a fresh temporary directory
(`/var/folders/ft/nvmmb2255d33f0hl4hhbzs9w0000gn/T/tmp.JWov7HJM5O`) with explicit
`--provider mock`:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/runs"
RUN=$(ls -d "$TMP"/runs/2* | sort | head -n 1)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal stability --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal order --provider mock --run "$RUN" -n 2 --seed 0
PYTHONDONTWRITEBYTECODE=1 python -m tribunal ablation --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal persona --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal facts --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
OUT="$TMP/batch" N_RUNS=2 REPS=2 ABL=2 EXTRA="--provider mock" PYTHONDONTWRITEBYTECODE=1 bash scripts/run_all.sh
```

Observed: all commands exited 0. Case runs produced
`20261222-094717-curated-synthetic-demo-v1__curated-synthetic-demo-v1-r01/r02` with
`reviewed: true`, execution mode `mock`, model `curated-synthetic-demo-v1`; `results.json`
and `manifest.json` contained `synthetic_demo.kind = curated_prewritten` with
`live_calls: false`, `provider_calls: 0`, tokens "not applicable — no provider was called"
and cost "none — no provider was called". `metrics.json` had `tokens.available: false` and
`cost.available: false` (no fabricated usage/cost); `call_log.jsonl` contained 14 records;
`isolation_report.json` had 9 checks with overall status `PASS`. Judge verdicts remained
separate: Judge A NOT JUSTIFIED, Judge B JUSTIFIED, Judge C NOT JUSTIFIED. Experiments and
evaluations wrote schema-v2 artifacts with unreviewed/legacy warnings preserved; evaluation
files (`persona_fidelity`, `fact_discipline`) were present. The batch sequence wrote two run
directories with three experiment report pairs each, plus two evaluation report pairs.

## 4. Historical artifact integrity

Pre-edit snapshot of all 137 files under `runs/`: `/tmp/turn04b_runs_before.sha256`.

```sh
shasum -a 256 -c /tmp/turn04b_runs_before.sha256
```

Observed exit code 0: 137/137 lines reported `OK`, no failures, before or after the smoke
commands and visual checks (`/tmp/turn04b_runs_after_check.log`). No historical `runs/` file
was overwritten, renamed or mass-edited.

## 5. Streamlit AppTest and server-side security checks

- All 11 `tests/test_turn04b_ui_security.py` tests passed with `llm.make_client` patched to
  fail if a page load, navigation, replay view or Research Lab render attempted a model call.
- Opening Arguments, Judicial Chamber or Audit Inspector in an empty session created no client;
  clicking each empty-state demo button called `make_client("mock")` exactly once and completed
  the trial (`trial_status == "completed"`).
- Research Lab test confirmed no `research_path` text input, presence of `research_source`
  selectbox, no absolute path in rendered text, and no path strings returned by discovery.
- Unit tests on `tribunal.research_sources.discover_artifacts` verified resolved containment,
  symlinked root/file rejection, oversized-file skip, depth bound, traversal rejection and no
  absolute paths in output.
- Recorded replay tests with monkeypatched fixture roots verified the default empty index,
  approved fixture loading, rejection of wrong manifest hash/approval metadata/mock or failed
  fixture/tampered manifest, path traversal/symlink rejection, and no absolute-path leakage.

## 6. Browser/visual verification (Playwright/Chromium, offline mock only)

Headless Chromium ran against a local `streamlit run streamlit_app.py --server.headless true
--server.port 8767` server. Only the explicit offline synthetic demonstration control was
clicked; no live provider was configured or selected. Viewports: desktop `1440×1250` and mobile
`390×844`. Artifacts were written only under `/tmp/turn04b-visual/` (`report.json`,
`streamlit.log`, and desktop/mobile screenshots for dossier, completed courtroom, arguments,
chamber, research, audit and idle courtroom).

Observed (`/tmp/turn04b-visual/report.json`):

- Zero `pageerror` events on desktop and mobile.
- Zero horizontal overflow (`document.documentElement.scrollWidth - window.innerWidth == 0`)
  in every checked section/state.
- Dossier showed `4 advocates`, `3 judges`, `8 agreed facts`, `6 open questions`, official
  evidence restrictions and primary actions below the question.
- Clicking **Run offline synthetic demonstration** completed the curated synthetic demo; the
  completed courtroom showed the synthetic prewritten label, defense/prosecution/gold badge
  styling, agent cards and the recorded trial replay section with the honest empty-state
  guidance and import process.
- Arguments showed **Mandatory admissions** and **Responses to the six agreed open questions**;
  Judicial Chamber showed assigned questions and separate `JUSTIFIED` / `NOT JUSTIFIED`
  verdicts; Audit Inspector showed **Execution overview**; Research Lab rendered approved
  source selection with no absolute server path in page text.
- Mobile sidebar opened/navigated/closed cleanly and all states re-rendered without overflow.

This is scripted viewport/DOM verification plus manual screenshot inspection, not a formal
WCAG/axe or screen-reader audit.

## 7. Verification boundaries and remaining work

- No live provider call was made; live API behavior, live failure/retry UX, provider usage/cost
  capture and live persona/semantic compliance remain unverified.
- No approved recorded-trial fixture exists in `fixtures/recorded/index.json`; approved-fixture
  rendering was tested offline using temporary synthetic fixtures marked live/completed.
- Deterministic validators/markers, Python curation and mock/scripted clients cannot establish
  semantic truth of claims, internal model independence or grader accuracy; human labels and
  independent semantic review remain outstanding.
- Public deployment safeguards are incomplete: no authentication/allow-list, per-user
  rate/cost limiting or cloud secret-store verification. Do not expose a live-key deployment
  publicly without adding them.
- No commit, push or deployment was performed.
