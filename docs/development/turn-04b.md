# Build Turn 04B — Demonstration quality and UI refinement

[Verification](../verification/turn-04b.md) · [Case-pack compliance](../case-pack-compliance.md) · [Requirements traceability](../requirements-traceability.md) · [Audit trail](../../AUDIT_TRAIL.md)

Date: 2026-12-22. Base: commit `f53101f` (frontend review findings) on top of Turn 04
implementation commit `e69dcf9`; changes are uncommitted. No commit, push, deployment or live
provider call was made; no `.env` contents were read.

## Review findings

- Offline mock responses contained generic placeholders rather than substantive case arguments.
- Research Lab exposed a free-form server filesystem path input.
- Primary homepage actions required excessive scrolling past repeated metadata/rules.
- Evidence cards used generic F1–F8 labels with no descriptive titles, and links had to resolve
  the exact fact.
- Waiting/idle courtroom cards showed unavailable technical metrics and repetitive notices.
- No read-only way existed to inspect an approved, genuinely completed live trial.
- No complete case-asset-pack compliance matrix existed.

## Objective

Improve demonstration quality, presentation and public-deployment readiness while preserving
the official case asset pack, seven-agent isolation/review protocol, separate judge verdicts,
auditability, the 95-test baseline and historical `runs/` artifacts.

## Decisions and implementation

### 1. Substantive offline demonstration (`tribunal/demo.py`, `tribunal/llm.py`, `tribunal/audit.py`, `tribunal/pipeline.py`)

- Added a separate `CuratedDemoClient` served by `make_client("mock")`. The lightweight
  `MockClient` remains untouched for tests/plumbing and for the Research Lab's explicit mock
  experiment demonstration.
- Curated text is clearly labelled **synthetic curated prewritten demonstration — fixed offline
  text, not live model generation**. `DEMO_METADATA` records `kind: curated_prewritten`,
  `live_calls: false`, `provider_calls: 0`, tokens/cost not applicable, and a verification note
  that deterministic checks do not establish semantic truth.
- Four advocates (Jon, Tyrion, Daenerys, Grey Worm) each have their assigned side, three
  substantive fact-cited points, strongest objection + answer, doubt, closing ≤120 words,
  mandatory admissions, all six open-question responses, tone and explicit labels on guesses,
  predictions, estimates and counterfactuals. All F1–F8 facts are cited across the demo.
- Three judges (Kant, Mill, Arendt) each issue one permitted verdict (Kant NOT JUSTIFIED, Mill
  JUSTIFIED, Arendt NOT JUSTIFIED), a philosophical main principle, three fact-cited reasons,
  strongest objection + answer, doubt, the assumption that could reverse their ruling, all five
  assigned questions repeated/answered with facts, and explicit `limits_application` respecting
  fictional-lens/non-impersonation/Arendt slogan limits. Verdicts remain separate with no merged
  or majority field.
- `pipeline.py` persists `synthetic_demo` metadata in `results.json` and `audit.py` copies it
  into `manifest.json`; no tokens/cost are fabricated. Optional structured schema fields
  (`admissions`, `open_questions`, `tone` for advocates; `questions`, `limits_application` for
  judges) are validated when present, while legacy outputs lacking them still validate.

### 2. Read-only recorded trial replay (`tribunal/recorded.py`, `fixtures/recorded/`, `tribunal/ui/courtroom.py`)

- Added an empty schema-v2 `fixtures/recorded/index.json` registry and `fixtures/recorded/README.md`
  documenting sanitization, leader approval, manifest SHA-256 registration and import steps.
- `recorded.load_approved_fixtures()` accepts only entries with required approval fields,
  matching manifest SHA-256, passing `verify_manifest` checksums, status `completed`, reviewed
  `true`, schema v2 and `execution_mode: live`; invalid/mock/failed/tampered, traversal and
  symlink entries are rejected. Views are sanitized and never contain server paths.
- Live Courtroom displays a read-only replay section making zero model calls. With no approved
  fixtures it shows the honest unavailable state and import/approval process, clearly distinct
  from the curated synthetic demonstration. Approved fixtures render provenance, model,
  approval metadata, original evidence trace F1–F8 and the three separate judge verdicts.

### 3. Research Lab security and presentation (`tribunal/research_sources.py`, `tribunal/ui/research.py`)

- Removed the public `research_path` text input. The UI uses a server-populated
  `research_source` selectbox from `research_sources.approved_sources()` (project `runs/` plus
  validated approved recorded fixtures; never user/env-derived paths).
- Discovery enforces resolved-path containment, rejects symlinked roots/files and `..` paths,
  limits files to 5 MB, depth to 4, scanned entries to 2000 and processed matching files to 400,
  and returns only relative artifact keys/run names and parsed data—no absolute paths.
- Presentation prioritizes experiment title, source label, run name, model identity, sample
  size and provenance status with Plotly charts and JSON expanders. Missing sources state
  directory not found and show no artifacts/charts; legacy/unreviewed warnings remain.
- An explicit **Generate labelled synthetic mock demonstration** button still runs
  `MockClient` in a temporary directory and labels results as synthetic mock observations
  displayed separately and never combined with saved measurements.

### 4–6. UI refinement (`tribunal/ui/`, `tribunal/facts.py`)

- Added descriptive `FACT_TITLES` for F1–F8 without changing original `FACTS` text; fact cards
  and citation resolution show title + original text, and every citation link opens the correct
  fact in Arguments and Judicial Chamber.
- Case Dossier now places the official case question first, four overview metrics (`4
  advocates`, `3 judges`, `8 agreed facts`, `6 open questions`) and primary actions directly
  below it; removed duplicate metadata and repeated decision-time rule language while retaining
  official evidence restrictions and scope.
- Courtroom hides unavailable technical metrics until a run starts, shows real validation/review
  status after completion, and applies restrained defense/prosecution/gold badge accents to
  cards/panels. Curated demo results carry explicit warning text.
- Empty Arguments, Judicial Chamber and Audit Inspector states provide concise "no model calls"
  guidance and direct buttons that run the offline synthetic demonstration once. Audit Inspector
  retains its eight tab labels and renders an explicit Execution overview.
- Separate judge verdicts remain side by side; no merged verdict, majority ruling or winner is
  displayed.

### 7–8. Packaging and case-pack compliance (`docs/case-pack-compliance.md`)

- Added `docs/case-pack-compliance.md` mapping every official pack section (preface, Assets
  01–08, F1–F8, six open questions, evidence restrictions, every advocate must-admit/must-not,
  judge questions and limits) to source page, implementation, verification/tests, current
  status and remaining verification. It distinguishes implemented structural constraints and
  synthetic demonstration coverage from unverified live semantic compliance.

## Files created or modified

Created: `tribunal/demo.py`, `tribunal/recorded.py`, `tribunal/research_sources.py`,
`fixtures/recorded/index.json`, `fixtures/recorded/README.md`,
`tests/test_turn04b_refinement.py`, `tests/test_turn04b_ui_security.py`,
`docs/case-pack-compliance.md`, `docs/development/turn-04b.md`,
`docs/verification/turn-04b.md`.

Modified: `tribunal/facts.py`, `tribunal/llm.py`, `tribunal/prompts.py`, `tribunal/validate.py`,
`tribunal/pipeline.py`, `tribunal/audit.py`, `tribunal/ui/components.py`,
`tribunal/ui/sidebar.py`, `tribunal/ui/dossier.py`, `tribunal/ui/arguments.py`,
`tribunal/ui/chamber.py`, `tribunal/ui/courtroom.py`, `tribunal/ui/research.py`,
`tribunal/ui/audit_inspector.py`, `tests/test_turn04_app.py` (two legacy Research Lab tests
updated from `research_path` input to monkeypatched approved-source selection without
weakening assertions), `README.md`, `CONTEXT.md`, `SPECIFICATION.md`,
`docs/requirements-traceability.md`, `AUDIT_TRAIL.md`.

Historical `runs/` were not modified.

## Verification summary

- Failing-first red evidence: `/tmp/turn04b_red_refinement.log` records 8 failures in 0.32s
  before backend modules/compliance doc existed; UI security tests also failed at collection
  because `FACT_TITLES` was not yet defined.
- Final offline suite: `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider` →
  `114 passed in 35.47s` (95 baseline + 8 refinement + 11 UI tests).
- Offline mock CLI/batch smoke in a temporary directory with explicit `--provider mock`
  completed all six commands and batch script with exit 0; results/manifests showed
  `synthetic_demo.kind == curated_prewritten`, 14 call-log records, unavailable token/cost
  metrics, separate verdicts and PASS isolation checks. All 137 historical `runs/` files matched
  `/tmp/turn04b_runs_before.sha256`.
- Headless Chromium checks at desktop 1440×1250 and mobile 390×844 covered all six sections plus
  completed curated demo, with zero page errors and zero horizontal overflow; screenshots/report
  written only under `/tmp/turn04b-visual/`. No live provider was selected.

See [Turn 04B verification](../verification/turn-04b.md) for commands and observed outputs.

## Remaining limitations and verification boundary

- No live provider calls, live failure/retry behavior, real usage/cost capture or live persona/
  semantic compliance were verified.
- Curated demo text is prewritten synthetic content, not model quality evidence; deterministic
  validators cannot prove claim-level fact support or philosophical fidelity.
- No approved recorded-trial fixture exists yet; the honest empty replay state is default and
  fixture rendering was verified offline with temporary synthetic live-marked fixtures.
- Research Lab discovery hardening is app-level; public deployment still lacks authentication/
  allow-list, per-user rate/cost limiting and cloud secret-store verification.
- No formal WCAG/axe or screen-reader audit was run; responsive checks cover two viewports.
