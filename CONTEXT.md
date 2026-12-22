# Tribunal project context

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md) · [Case-pack compliance](docs/case-pack-compliance.md)

## Current state

Build Turn 04B (2026-12-22) refines demonstration quality, presentation and public-deployment
readiness on top of the Turn 04 six-section Streamlit UI and Turn 02/03 pipeline/audit bundle.
No commit, push, deployment or live provider call was made; historical `runs/` artifacts remain
untouched (137 files hash-verified).

- **Curated synthetic demonstration (`tribunal/demo.py`).** `make_client("mock")` returns a
  separate `CuratedDemoClient` (`model: curated-synthetic-demo-v1`, `execution_mode: mock`,
  provider `curated_synthetic_demo`) that serves fixed, prewritten text grounded strictly in the
  official pack: F1–F8, all six open questions, every advocate must-admit/must-not constraint,
  three fact-cited points, answered objection, doubt, closing ≤120 words, tone, assigned judge
  verdicts, five assigned questions and limits. Results/manifests carry `synthetic_demo`
  metadata (`kind: curated_prewritten`, zero provider calls, tokens/cost not applicable) and
  labels say synthetic/prewritten/not live. The lightweight `MockClient` remains for plumbing,
  tests and the Research Lab's labelled synthetic mock demo. Curated text is not live generation
  or semantic proof.
- **Read-only recorded trial replay (`tribunal/recorded.py`, `fixtures/recorded/`).** Loads only
  approved, sanitized, completed live schema-v2 fixtures listed in `fixtures/recorded/index.json`
  after manifest SHA-256 and `verify_manifest` integrity checks; rejects mock/failed/tampered,
  traversal and symlink entries; never exposes absolute paths or makes model calls. The default
  index is honestly empty with an import/approval process documented in the README and UI.
- **Research Lab hardening (`tribunal/research_sources.py`, `tribunal/ui/research.py`).** Removed
  the free-form filesystem path input; discovery is restricted to server-approved read-only
  roots (project `runs/` and validated approved fixtures), enforces resolved-path containment,
  rejects symlinks, bounds file size (5 MB), depth (4), entries (2000) and files (400), and never
  returns absolute paths. The UI shows friendly experiment/model/sample/provenance metadata,
  JSON/text expanders, legacy/unreviewed warnings and a clearly separated synthetic mock demo
  that is never combined with saved measurements.
- **UI refinements (`tribunal/ui/`).** Homepage puts the official question first, four overview
  metrics (`4 advocates`, `3 judges`, `8 agreed facts`, `6 open questions`) and primary actions
  immediately below it; removes duplicate metadata and repeated decision-time wording while
  keeping official evidence restrictions. F1–F8 cards use descriptive titles (`FACT_TITLES`)
  while preserving original fact text; every citation button resolves the correct fact. Courtroom
  hides unavailable technical metrics until execution, uses restrained defense/prosecution/gold
  accents, keeps actual validation/review status visible, and offers direct synthetic-demo
  navigation from empty Arguments, Judicial Chamber and Audit Inspector states. Separate judge
  verdicts are preserved; no merged/majority/winner verdict exists.
- **Safeguards and audit bundle (Turn 03/04).** Explicit offline vs live provider selection,
  live confirmation, server-side call limits (`TRIBUNAL_MAX_MODEL_CALLS` default 60, max 500) and
  bounded retries (default 2, max 5); sanitized partial failure persistence and audit bundle
  (`context.json`, `call_log.jsonl`, `isolation_report.json`, `evidence_trace.json`,
  `metrics.json`, `manifest.json`) with checksum verification and safe ZIP export. Batch runs
  require explicit `EXTRA="--provider mock|openai"` and live batches require `ALLOW_LIVE=1`.
- **Documentation.** [Case-pack compliance matrix](docs/case-pack-compliance.md) maps Assets
  01–08, F1–F8, six open questions, advocate admissions/prohibitions and judge questions/limits
  to implementation, tests, status and remaining verification. Turn 04B evidence is in
  [verification](docs/verification/turn-04b.md) and [development log](docs/development/turn-04b.md).

See also [Turn 04 verification](docs/verification/turn-04.md), [Turn 03 verification](docs/verification/turn-03.md) and [Turn 02 verification](docs/verification/turn-02.md).

## Case inputs

The [case asset pack](The%20Tribunal_%20the%20Jon%20Snow%20case%20asset%20pack.docx) is the
course source. Asset 01 supplies the agreed events, six open questions and evidence rules.
Assets 02–05 assign advocates their side, tone, must-admit and must-not constraints; Assets
06–08 give each judge three books, five questions and limits. Runtime prompts use Python
transcriptions in [facts.py](tribunal/facts.py), [profiles.py](tribunal/profiles.py) and
[prompts.py](tribunal/prompts.py); editing the Word file alone does not change prompts.
Decision-time evidence restrictions take precedence over character background; novels,
interviews, fan theories and modern criminal law stay prohibited unless the exercise leader
clearly authorizes them. Deterministic validation and marker warnings are leads, not
semantic proof.

## Execution and configuration

`python -m tribunal` enters the parser via [__main__.py](tribunal/__main__.py). Four parallel
advocate drafts pass structural validation and an assignment-aware review before the pipeline
renders arguments for three parallel judge calls; each judge draft receives the same two-stage
check. Each role record retains model, output, attempts, sanitized failures and nested review
records; separate verdicts stay separate. Every new case writes the Turn 03 audit bundle. See
[runtime audit reference](docs/runtime-audit.md).

Run from the project root; `.env` is optional and explicitly exported variables take precedence.
Live settings: `TRIBUNAL_BASE_URL`, `TRIBUNAL_API_KEY`, `TRIBUNAL_MODEL`,
`TRIBUNAL_MAX_TOKENS`, `TRIBUNAL_REASONING_EFFORT`; server caps: `TRIBUNAL_MAX_RETRIES`
(default 2, max 5), `TRIBUNAL_MAX_MODEL_CALLS` (default 60, max 500). Defaults: 1,800 output
tokens; temperature 0.7 for case calls, 0 for graders. Mock mode bypasses live configuration.
See [.env.example](.env.example) and [llm.py](tribunal/llm.py).

## Experiments and evaluations

Experiments reuse accepted advocate arguments from one saved run. `stability` repeats judge
calls; `order` shuffles argument order; `ablation` compares `full`, `no_questions`, `name_only`
and identity-free `bare` judge prompts. `persona` and `facts` evaluations grade valid outputs
from saved runs. All new artifacts use schema v2 with explicit provenance, valid-only metrics,
explicit ties/unavailable states, same-model warnings and legacy labeling; invalid outputs are
never verdicts, stable outcomes or majorities. See [experiments.py](tribunal/experiments.py),
[evals.py](tribunal/evals.py), [provenance.py](tribunal/provenance.py) and
[scripts/run_all.sh](scripts/run_all.sh).

## Historical artifacts and limitations

Historical `runs/` artifacts and the baseline inventory are preserved; see
[docs/artifact_inventory.md](docs/artifact_inventory.md). They predate schema-v2 provenance and
audit capture, so missing metadata is labeled unavailable and never reconstructed. Historical
Gemini eval/ablation artifacts remain legacy/unreviewed; no human labels or grader-accuracy
ground truth exist. Deterministic context checks do not prove internal model independence,
semantic support, persona fidelity or live-provider behavior. No live call was made in Turn
04B; approved recorded-trial fixtures are not yet available (empty default index).

## Web interface

The [Streamlit entry point](streamlit_app.py) wraps the same client factory, pipeline and
audit schemas. Six sections: Case Dossier, Live Courtroom (including read-only recorded
replay), Arguments, Judicial Chamber, Research Lab and Audit Inspector. Opening or navigating
sections makes no model calls. A curated synthetic offline demo runs only from explicit
buttons; live execution requires provider selection plus separate confirmation. Research Lab
reads only server-approved sources and never exposes server paths. Audit Inspector provides
eight tabs, sanitized context/log/evidence/isolation views and in-session downloads for
completed or failed runs. Browser checks covered desktop 1440×1250 and mobile 390×844 without
overflow or page errors; this is not a formal WCAG/screen-reader audit.

## Next tasks

1. Obtain independent human semantic labels for claim support and persona fidelity; report
   human/grader agreement without claiming accuracy from unlabeled data.
2. Authorize live-provider verification for live execution, failure/retry behavior, usage/cost
   capture and batch limits; never use `.env` or credentials in offline tests.
3. Approve and sanitize a genuinely completed live run as the first recorded replay fixture
   (or keep the honest empty/import state).
4. Remaining proposed work: manual per-draft approve/reject editing, authentication/allow-list,
   per-user rate/cost limiting, cloud secret-store verification, formal accessibility audit and
   committed baseline/model-revision pinning.
