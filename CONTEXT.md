# Tribunal project context

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md)

## Current state

Build Turn 02 (2026-12-22) corrected the backend defects found in the Turn 01 review while
preserving the Python + Streamlit architecture and all historical `runs/` artifacts.

- Case runs and experiments write schema-v2 provenance (`prompt_version`, prompt hashes,
  execution mode, models and sanitized provider config). Experiments and evaluations are marked
  `reviewed: false`; normal case runs mark `reviewed: true`.
- Model-visible prompts contain no routing markers. Mock routing is out-of-band; judge variants
  are `full`, `no_questions`, `name_only` and identity-free `bare`.
- Failed provider calls and validation retries persist attempt metadata (`attempt`, `agent`,
  `stage`, `trial`, `timestamp`, `error_category`, `retry_status`, `validation_outcome`) and
  sanitized errors. Partial role records are saved; incomplete cases do not write
  `results.json` or `report.md`.
- Stability, order-effect and ablation metrics exclude `INVALID` observations from valid
  counts, rates, agreement and majority. Ties and insufficient valid observations are explicit
  unavailable states. Raw observations remain in experiment records for audit.
- Evaluations record evaluator/generator provenance, warn when the grader is the same model as
  the generator, and recommend human checking. No human agreement labels are claimed.
- Validation rejects malformed/nested fact IDs, wrong field types, empty strings, invalid
  verdicts and closings over 120 words; warnings flag out-of-bounds sources, hindsight and
  unlabeled predictions. Deterministic checks remain leads, not semantic proof.

See [verification](docs/verification/turn-02.md) for red/green test evidence, smoke checks and
historical artifact hash verification.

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
order, provenance and prompt hashes, but not exact HTTP request payloads or headers.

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
- No commit was created in Turn 02; working-tree diffs and hashes are the reproducible record.

## Web interface

The [Streamlit entry point](streamlit_app.py) uses the same client factory, case pipeline and
report renderer as the CLI. A live run requires an explicit click; a failed live run enables a
separate mock fallback, whose results are labeled simulated. Runs use temporary output
directories; completed results and sanitized failed records remain downloadable during the
session. [Setup](README.md#streamlit-interface)

## Next tasks

1. Capture exact runtime context and request payload metadata (redacted) for future runs under
   a committed schema, so audit reconstruction does not depend on current templates.
2. Add human-labeled calibration samples and inter-rater agreement for persona/fact graders.
3. Expand TRB-13–TRB-24 proposed engineering work: interactive courtroom, research dashboard,
   deployment safeguards, audit-bundle manifest, accessibility/responsive presentation.

See [requirements traceability](docs/requirements-traceability.md) and
[Turn 02 development log](docs/development/turn-02.md) for status and remaining gaps.
