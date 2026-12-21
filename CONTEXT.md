# Tribunal project context

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md)

## Current state

Build Turn 03 (2026-12-22) adds execution-scoped runtime auditability on top of Turn 02 without
changing the seven-agent protocol, fail-closed review gates, valid-only experiments or historical
`runs/` artifacts.

- Every case run writes a sanitized audit bundle: `context.json` (actual invocation-boundary
  system/user inputs, hashes, settings and provider request-hash verification), append-only
  `call_log.jsonl` (generation/review/repair/retry attempts, timings, outcomes, actual reported
  token usage when available and sanitized error categories), `isolation_report.json` (ISO-01 to
  ISO-09 deterministic checks), `evidence_trace.json` (F1–F8 trace plus reverse claim lookup and
  label analysis), `metrics.json` (separated wall/provider timings, counts, per-agent durations,
  tokens, citations, optional explicit-price cost) and `manifest.json` (schema-v2 provenance and
  SHA-256 checksums excluding itself). Completed runs additionally write `results.json` and
  `report.md`; failed/partial runs retain available audit artifacts and role records but withhold
  completed reports.
- Trial and call IDs are unique per execution; deterministic context capture records sanitized
  messages actually passed at the invocation boundary and verifies live request hashes against
  the actual sanitized HTTP payload. Hidden reasoning/CoT, credentials, headers and provider
  response bodies are never persisted. Deterministic redaction is pattern-based and documented as
  a limitation.
- `tribunal.audit.verify_manifest` verifies integrity and detects modified/missing artifacts;
  `export_audit_bundle`/`build_audit_bundle` produce symlink-safe, whitelist-only ZIP archives for
  completed and failed runs. Streamlit preserves the bundle bytes in session state before
  temporary-directory cleanup. Optional progress callbacks report real lifecycle events without
  coupling the runtime to Streamlit.
- Human calibration templates (`tribunal/calibration.py`) cover claim support and persona
  fidelity; human fields remain empty and agreement metrics unavailable until a human records
  labels. Model/deterministic evaluations are not ground truth.
- Turn 02 schema-v2 provenance, out-of-band mock routing, four judge variants
  (`full`, `no_questions`, `name_only`, `bare`), valid-only experiment metrics, sanitized error
  handling and legacy labeling remain in place.

See [Turn 03 verification](docs/verification/turn-03.md) and
[runtime audit reference](docs/runtime-audit.md) for artifact schemas, commands, red/green test
evidence, smoke checks and remaining limitations.

## Case inputs

The [case asset pack](The%20Tribunal_%20the%20Jon%20Snow%20case%20asset%20pack.docx) is the
course source. Asset 01 supplies the agreed events and six open questions about urgency,
necessity, authority, motive, proportion and responsibility. Assets 02–05 assign advocates
their side, concessions, blind spots and limits. Assets 06–08 give each judge three books,
questions and limits. Runtime prompts use Python transcriptions in
[facts.py](tribunal/facts.py), [profiles.py](tribunal/profiles.py) and
[prompts.py](tribunal/prompts.py); editing the Word file alone does not change prompts.

## Execution and configuration

`python -m tribunal` enters the parser via [__main__.py](tribunal/__main__.py). Four parallel
advocate drafts must pass structural validation and a separate assignment review before the
pipeline renders their arguments in the recorded order for three parallel judge calls. Each
judge draft receives the same two-stage check against its own assignment. Separate verdicts
are rendered side by side and never merged. The runtime uses the standard library; tests use
pytest.

Each role record holds model, key, parsed output, acceptance flag, warnings and numbered
attempts with raw text, validation errors and sanitized failure metadata. Review records are
nested under the corresponding attempt. The aggregate duplicates role records and stores seed,
order, provenance and prompt hashes. In addition, every case execution writes the Turn 03 audit
bundle (`context.json`, `call_log.jsonl`, `isolation_report.json`, `evidence_trace.json`,
`metrics.json`, `manifest.json`) with trial/call IDs, hashes and checksums; raw HTTP payloads,
hidden reasoning and headers are not persisted. See [runtime audit reference](docs/runtime-audit.md).

Run from the project root to load `.env`; explicitly exported variables take precedence. Live
settings are `TRIBUNAL_BASE_URL`, `TRIBUNAL_API_KEY`, `TRIBUNAL_MODEL`,
`TRIBUNAL_MAX_TOKENS` and `TRIBUNAL_REASONING_EFFORT`. Defaults: 1,800 output tokens,
temperature 0.7 for case calls and 0 for graders. Mock mode bypasses live configuration.
See [.env.example](.env.example) and [llm.py](tribunal/llm.py).

## Experiments and evaluations

Experiments reuse accepted advocate arguments from one saved run. `stability` repeats the judge
call on the same input; `order` shuffles the argument order; `ablation` compares `full`,
`no_questions`, `name_only` and `bare` judge prompts. All use schema-v2 records with raw
observations, sample sizes, explicit ties/unavailable states and provenance marking experiments
unreviewed. `persona` and `facts` evaluations consume valid outputs from one or more saved runs
and save per-agent results alongside aggregate JSON/Markdown reports. Invalid grading calls are
recorded and excluded from aggregates. See [experiments.py](tribunal/experiments.py),
[evals.py](tribunal/evals.py), [report.py](tribunal/report.py) and
[scripts/run_all.sh](scripts/run_all.sh).

## Key decisions

- **Decision-time evidence precedence**: the agreed record and HBO series through S8E6 at the
  decision moment control; background and subsequent events are orientation only and must not
  justify the killing. Prohibited sources stay disabled unless the exercise leader explicitly
  authorizes them. The pack's leader-exception sentence is restored.
- **Labels where they appear**: predictions, unverified motivations, assumptions and
  counterfactual alternatives require explicit labels at each location.
- **Anonymized ablation**: `bare` is identical for all judge slots and contains no philosopher
  identity, school, profile principles, judge identifiers or routing metadata. `name_only`
  intentionally retains only name/title/based-on identity.
- **Valid-only experimental metrics**: `INVALID` is never a verdict, stable outcome, agreement
  match or majority winner. At least 2 valid observations are required for rates; ties are
  explicit. Raw records are preserved separately from derived metrics.
- **Failure persistence and sanitization**: partial records survive later failure; provider
  error bodies, headers keys and credentials are never persisted. Review gates still fail
  closed.
- **Provenance over silent reinterpretation**: old experiment/eval artifacts are labeled
  legacy/unreviewed in reports and not rewritten. New artifacts carry schema v2 provenance.
- **Same-model warning**: graders that share the generator model emit an explicit warning and
  human checking recommendation; historical Gemini evaluations are not treated as independent.

## Historical artifacts and evidence limits

The baseline file inventory and saved-collection snapshot (2026-12-21) moved to
[docs/artifact_inventory.md](docs/artifact_inventory.md), preserving 199 inventory links and
hashes. Historical `runs/` directories remain untouched and ignored by Git.

- Historical role records predate schema-v2 provenance and the asset-pack review field. Exact
  HTTP messages and provider responses were never saved, so historical prompts can only be
  approximated from current templates.
- Historical ablation artifacts contain judge identity leakage (`[ROLE:judge:<key>]` and, in
  `bare`, slot-specific markers) and were produced under the old experiment implementation;
  their recorded values are not comparable as corrected anonymized-bare measurements. New
  reports label legacy artifacts rather than reinterpreting their values.
- Historical evaluation artifacts used only a `grader_model` field and, in the Gemini
  collections, the same model that generated the case outputs. No independent human labels
  exist; agreement and grader accuracy remain unverified.
- Earlier saved collections (`runs/first`, `runs/gemini-check`, `runs/exp1`, `runs/gemini-full`,
  `runs/mock`) were produced before Turn 02; only `mock` was offline plumbing evidence and no
  live calls were made in Turn 02.
- No commit was created in Turn 02 or Turn 03; working-tree diffs and hashes are the
  reproducible record.
- Turn 03 runtime context capture applies only to new executions. Historical runs lack these
  artifacts and are not reinterpreted; `verify_manifest` reports them as missing manifest.
- No human calibration labels exist yet; deterministic redaction and isolation/evidence checks
  have explicit verification boundaries and do not establish semantic truth or internal model
  independence.

## Web interface

The [Streamlit entry point](streamlit_app.py) uses the same client factory, case pipeline and
report renderer as the CLI. A live run requires an explicit click; a failed live run enables a
separate mock fallback, whose results are labeled simulated. Runs use temporary output
directories; completed results, sanitized failed records and the sanitized audit ZIP bundle are
preserved in session state for download during the session. A dedicated progress UI and
interactive courtroom workflow are not implemented. [Setup](README.md#streamlit-interface)

## Next tasks

1. Record human labels for the calibration templates and report human/model agreement; current
   templates are intentionally blank.
2. Independent semantic review of evidence trace support and live-model compliance with profiles,
   limits and label rules; offline deterministic checks cannot establish semantic truth.
3. Proposed TRB-18–TRB-21 and TRB-24 work: interactive courtroom, research dashboard, deployment
   safeguards, accessibility/responsive presentation, and a committed baseline/model revision
   pinning workflow for reproducible live runs.

See [requirements traceability](docs/requirements-traceability.md) and
[Turn 02 development log](docs/development/turn-02.md) for status and remaining gaps.
