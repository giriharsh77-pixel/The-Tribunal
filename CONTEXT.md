# Tribunal project context

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md)

## Current state

Build Turn 04 (2026-12-22) adds a six-section interactive Streamlit courtroom and research
app on top of the Turn 02/03 pipeline and audit bundle: Case Dossier, Live Courtroom,
Arguments, Judicial Chamber, Research Lab and Audit Inspector. No commit, push, deployment or
live provider call was made; historical `runs/` artifacts remain untouched.

- **Safeguards (`safeguards.py`, `pipeline.py`, `scripts/run_all.sh`).** Bounded limits
  (`DEFAULT_MAX_RETRIES=2`, `DEFAULT_MAX_MODEL_CALLS=60`, `MAX_BOUNDED_RETRIES=5`,
  `MIN_STANDARD_MODEL_CALLS=14`, hard cap 500), thread-safe call-budget reservation and
  sanitized `call_limit_exceeded` failures without `results.json`/`report.md`. Batch runs
  require explicit `--provider mock|openai` in `EXTRA`; live batches additionally require
  `ALLOW_LIVE=1`.
- **Six UI sections (`tribunal/ui/`).** Render/navigation makes no model call. The sidebar
  shows identity, case ID, mode, trial status/ID, navigation, audit-ZIP download and a
  session-only new-trial action.
- **Courtroom/arguments.** Real `on_event` progress drives four advocate and three judge cards
  with stage/attempt/review/validation/duration details; judges wait for all advocates to pass
  review. Offline mock is an explicit button; live requires provider selection plus separate
  confirmation (re-checked in code) and shows the 14-call minimum and server caps. Arguments
  provide interactive F1–F8 fact cards and optional comparison. Judicial Chamber keeps three
  independent panels and never a merged verdict, majority or winner.
- **Research Lab.** Plotly charts read compatible schema-v2 stability/order/ablation/persona/
  facts/performance artifacts without mutation; missing/legacy artifacts stay explicit.
  Provenance labels come only from recorded metadata. An explicit button runs a labelled
  synthetic mock demo via `MockClient` in a temporary directory; no live experiment starts
  automatically and same-model evaluations remain flagged.
- **Audit Inspector.** Eight tabs cover overview, sanitized call-context inspector, searchable
  call log, ISO-01–ISO-09 checks, F1–F8 evidence explorer, validation/retries, manifest and
  Download centre; failed runs expose sanitized partial evidence and ZIP without completed
  artifacts.
- **Theme/deps.** `.streamlit/config.toml` sets the palette and disables usage stats
  (`secrets.toml` stays ignored); `requirements.txt` pins `streamlit==1.64.0` and
  `plotly==6.5.0`; dynamic model text is HTML-escaped.

See [Turn 04 verification](docs/verification/turn-04.md) and [development log](docs/development/turn-04.md).

## Previous build state — Turn 03

Build Turn 03 (2026-12-22) adds execution-scoped runtime auditability on top of Turn 02 without
changing the seven-agent protocol, review gates, valid-only experiments or historical `runs/`.

- Every case run writes a sanitized audit bundle: `context.json` (actual invocation-boundary
  messages, hashes, settings, live request-hash verification), append-only `call_log.jsonl`
  (lifecycle/retry attempts, timings, outcomes, reported usage, sanitized error categories),
  `isolation_report.json` (ISO-01–ISO-09 deterministic checks), `evidence_trace.json` (F1–F8
  trace and reverse claim lookup/labels), `metrics.json` (separated wall/provider timings,
  counts, tokens, citations, optional explicit-price cost) and `manifest.json` (schema-v2
  provenance and SHA-256 checksums). Completed runs add `results.json`/`report.md`;
  failed/partial runs keep audit artifacts/role records and withhold completed reports.
- Trial/call IDs are unique per execution; hidden reasoning/CoT, credentials, headers and
  provider bodies are never persisted; deterministic redaction is pattern-based and documented
  as a limitation. `verify_manifest` detects modified/missing artifacts; `export_audit_bundle`
  creates symlink-safe whitelist ZIPs for completed/failed runs; Streamlit preserves bundle
  bytes in session state; optional progress callbacks report real lifecycle events without
  coupling runtime to Streamlit.
- Human calibration templates (`calibration.py`) cover claim support and persona fidelity;
  human fields stay empty and agreement metrics unavailable until labels exist.
  Model/deterministic evaluations are not ground truth.
- Turn 02 schema-v2 provenance, out-of-band mock routing, judge variants (`full`,
  `no_questions`, `name_only`, `bare`), valid-only metrics, sanitized errors and legacy
  labeling remain.

See [Turn 03 verification](docs/verification/turn-03.md) and
[runtime audit reference](docs/runtime-audit.md) for schemas, commands, evidence and limits.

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
`TRIBUNAL_MAX_TOKENS` and `TRIBUNAL_REASONING_EFFORT`. Turn 04 adds optional server-side caps
`TRIBUNAL_MAX_RETRIES` (default 2, maximum 5) and `TRIBUNAL_MAX_MODEL_CALLS` (default 60,
maximum 500). Defaults: 1,800 output tokens, temperature 0.7 for case calls and 0 for graders.
Mock mode bypasses live configuration. Batch runs require explicit `EXTRA="--provider mock"`
(offline) or `ALLOW_LIVE=1 EXTRA="--provider openai"`.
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

The [Streamlit entry point](streamlit_app.py) is a thin coordinator over the same client
factory, pipeline and report/audit schemas as the CLI. The modular UI in
[tribunal/ui/](tribunal/ui/) provides six sections (Case Dossier, Live Courtroom, Arguments,
Judicial Chamber, Research Lab, Audit Inspector). Opening or navigating sections makes no
model calls. A mock trial runs only from the explicitly labelled offline button; a live run
requires selecting the live provider, checking an explicit confirmation and respects server
call limits and bounded retries. A failed live run is reported as failed with sanitized
evidence and is never silently replaced by mock output; the operator can choose the separate
offline mock demonstration or start a new trial. Completed results, failed partial records and
the sanitized audit ZIP bundle and artifacts are retained in Streamlit session state only for
the browser session, with downloads available after navigation and reruns. Playwright checks
at 1440×1250 and 390×844 covered the six sections and responsive sidebar without horizontal
overflow or page errors; this was not a formal WCAG/screen-reader audit.
[Setup](README.md#streamlit-interface)

## Next tasks

1. Record human labels for the calibration templates and report human/model agreement; current
   templates are intentionally blank.
2. Independent semantic review of evidence trace support and live-model compliance with profiles,
   limits and label rules; offline deterministic checks cannot establish semantic truth.
3. Live verification with an authorized provider: live confirmation end-to-end behavior,
   provider usage/latency, failed live-run UX and real batch limits.
4. Remaining proposed work: manual per-draft approve/reject editing, automated accessibility
   audit/screen-reader testing, authentication/allow-list, per-user rate/cost limiting, cloud
   secret-store setup and a committed baseline/model revision pinning workflow.

See [requirements traceability](docs/requirements-traceability.md),
[Turn 04 development log](docs/development/turn-04.md) and
[Turn 04 verification](docs/verification/turn-04.md) for status and remaining gaps.
