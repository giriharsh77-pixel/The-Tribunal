# Tribunal specification

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md)

TRB-JS-001 asks a moral and political question about a single act. The [case asset pack](The%20Tribunal_%20the%20Jon%20Snow%20case%20asset%20pack.docx) defines the case and required outputs.

The requirements are split into two classes:

- **Official baseline requirements (TRB-01–TRB-12)** describe the Python application and case procedure at the reviewed baseline, with Turn 02 corrections where confirmed defects were fixed. Each heading states measurable acceptance criteria and links verification evidence.
- **Proposed engineering enhancements (TRB-13–TRB-24)** are planned extensions. They are explicitly marked proposed/partial and must not be read as already implemented. Status and remaining work are tracked in [docs/requirements-traceability.md](docs/requirements-traceability.md).

Turn 02 verification evidence is in [docs/verification/turn-02.md](docs/verification/turn-02.md); development decisions are in [docs/development/turn-02.md](docs/development/turn-02.md). Turn 04B evidence is in [docs/verification/turn-04b.md](docs/verification/turn-04b.md), with the asset-pack requirement matrix in [docs/case-pack-compliance.md](docs/case-pack-compliance.md).

## TRB-01 Case and evidence

Every role receives the same TRB-JS-001 charge sheet. Decide whether Jon was justified at the time of the killing. Cite F1–F8 or supported HBO series events through S8E6. Label predictions, test alternatives, and exclude hindsight, novel-only events, interviews, fan theories and modern criminal law unless the exercise leader explicitly authorizes them in writing. Decision-time evidence restrictions take precedence over character background; subsequent events must not be used as justification. The exercise-leader exception sentence is restored in `facts.NOT_ALLOWED_EVIDENCE`.

Acceptance criteria:
- All role user prompts render the charge sheet containing F1–F8, the six questions and the exercise-leader exception.
- `validate_advocate`/`validate_judge` reject unknown, malformed, nested or non-string fact IDs and unknown verdicts.
- Deterministic scans emit warnings (not semantic proof) for prohibited-source markers, hindsight/subsequent-event references and unlabeled prediction/counterfactual language.
- Validator tests include nested/malformed fact inputs, abbreviations/newlines, empty strings, closing over 120 words and evidence-marker warnings.
- UI fact cards may display descriptive titles (`FACT_TITLES`) while preserving original agreed fact text; deterministic checks remain unable to prove claim-level semantic support.

Source — Case pack, Asset 01. [facts](tribunal/facts.py) · [validate](tribunal/validate.py) · [Verification](AUDIT_TRAIL.md#trb-01) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-02 Independent advocates

Jon and Tyrion argue for the defense. Daenerys and Grey Worm argue for the prosecution. Give each only their own role and the shared charge sheet. Require a one-sentence position, three points each citing at least one fact ID, an answered counterargument, a doubt and a closing of at most 120 words.

Acceptance criteria:
- Four advocate system prompts each contain only their own profile; user messages are identical shared charge-sheet input; no routing marker appears in model-visible messages.
- Validation requires all five fields, exactly 3 fact-cited points, non-empty strings, one-sentence position (abbreviation/newline safe) and closing ≤120 words.
- Each structurally valid advocate draft receives an assignment-aware review; a rejected or unreviewed draft prevents judging for that case.
- Normal full-profile trials require `admissions` with stable profile-specific IDs, `open_questions` covering all six questions, and `tone`; direct legacy validation and intentional ablations remain compatible. Semantic truth and denials remain reviewer responsibilities.

Source — Case pack, Assets 02–05. [prompts](tribunal/prompts.py) · [pipeline](tribunal/pipeline.py) · [Verification](AUDIT_TRAIL.md#trb-02) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-03 Independent judges

Give each judge all four arguments in the recorded order and the same charge sheet. Exclude other rulings. Apply Kant’s duty and right, Mill’s harm and liberty, or Arendt’s power and responsibility as a lens. Each returns JUSTIFIED or NOT JUSTIFIED, a main principle, at least two fact-cited reasons, an answered objection and a doubt. Present all three verdicts separately.

Acceptance criteria:
- All three judge user messages are byte-identical for the same saved order and contain all four advocate blocks; no judge prompt contains another judge’s ruling or judge identifiers in the user message.
- Validation requires exactly `JUSTIFIED` or `NOT JUSTIFIED`, non-empty `main_principle`, at least 2 fact-cited reasons, answered `strongest_objection`, non-empty `doubt`; Arendt outputs must not use “banality of evil” as a slogan.
- Case report renders three separate verdicts and never exposes a combined/merged verdict field; judge review must pass before `results.json`/`report.md` are written.
- Normal full-profile judge trials require all five assigned questions and `limits_application`; no-questions/name-only/bare variants omit assigned-question requirements and hidden identity/question text as appropriate. Legacy artifacts remain compatible.

Source — Case pack, Assets 06–08. [profiles](tribunal/profiles.py) · [report](tribunal/report.py) · [Verification](AUDIT_TRAIL.md#trb-03) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-04 Validation and retries

Parse a JSON object, validate the role fields and fact IDs, and return validation errors to the model. Default to two corrective retries. For a normal case, review each structurally valid draft against its assignment, evidence rules and output requirements. Send substantive findings back for revision and save the review alongside the draft. Require successful reviews for all four advocates before judging and for all three judges before issuing a report. Exhausted validation preserves the role records and fails the case.

Acceptance criteria:
- Default `max_retries=2` produces at most 3 attempts per call; invalid retry counts (`<0`, bool, non-int) are rejected before calls.
- Each attempt records 1-based `attempt`, `agent`, `stage`, `trial`, timestamp, errors/warnings, raw text when available, sanitized `error_category`, `retry_status` (`retry_scheduled`/`exhausted`/`accepted`) and `validation_outcome`.
- Provider errors, reviewer failure and validation exhaustion persist all role attempts (including nested `pack_review` attempts) but leave no `results.json` or `report.md`.
- No persisted artifact contains API keys, Authorization headers or raw provider response bodies.

Source — Implementation. [validate](tribunal/validate.py) · [pipeline](tribunal/pipeline.py) · [Verification](AUDIT_TRAIL.md#asset-pack-review-before-publication) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-05 Provider configuration

Support a deterministic mock and an OpenAI-compatible HTTP client. Resolve role-specific model overrides, support chat completions and Responses endpoints, and apply configured token and reasoning settings.

Acceptance criteria:
- `MockClient` makes no network call and routes by out-of-band context (or legacy marker only for direct legacy calls); pipeline messages contain no `[ROLE:]` metadata.
- `OpenAICompatClient` targets `/chat/completions` or `/responses` when configured, applies token/reasoning settings, and raises sanitized `LLMError` with a category on HTTP/transport failures.
- `LLMConfig` repr and `snapshot()` omit API keys; HTTP error bodies are redacted and never persisted.
- Live payload tests verify clean model-visible messages and no key leakage.

Source — Implementation. [llm](tribunal/llm.py) · [Verification](AUDIT_TRAIL.md#trb-05) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-06 Run and persistence

`run` accepts repeat, seed and optional shuffle. For a completed run, save the order, models, seed, elapsed time and role records in `results.json`, seven individual JSON records with raw validation attempts, and a Markdown report. Increment the seed for each repetition.

Acceptance criteria:
- A completed mock case creates `advocates/*.json` (4), `judges/*.json` (3), `results.json` and `report.md`, with `schema_version: 2`, `reviewed: true`, prompt version/hashes, execution mode and provider snapshots.
- `--repeat N` creates N separate run directories with seeds `seed..seed+N-1`; `--shuffle` records the shuffled order shown to judges.
- An incomplete case writes available partial role records and raises a `PipelineError` without writing aggregate `results.json`/`report.md`.
- Historical `runs/` artifacts are not modified.

Source — Implementation. [cli](tribunal/cli.py) · [pipeline](tribunal/pipeline.py) · [provenance](tribunal/provenance.py) · [Verification](AUDIT_TRAIL.md#trb-06) · offline smoke tests in [docs/verification/turn-02.md](docs/verification/turn-02.md)

## TRB-07 Stability

`stability` reuses a saved run’s arguments and order for n trials. Emit valid-only per-judge counts and stability, joint patterns and pairwise/all-judge agreement with explicit sample sizes. Invalid observations are retained raw but excluded from valid metrics; rates require at least 2 valid observations.

Acceptance criteria:
- `n` must be a positive integer (`bool`/non-int rejected with `ValueError`).
- Each judge summary includes `verdicts` (with `INVALID` for rejected outputs), valid-only `counts`, `total_trials`, `valid_trials`, `invalid_trials`, `excluded_trials`, `effective_n`, `justified_rate` (null if effective_n<2), `stable` (null if effective_n<2) and `stability_available`.
- `agreement` includes valid-only pairwise numerators/effective_n/excluded/rates, all-judge agreement detail/rate, and joint patterns only from trials where all three judges are valid; no division by zero.
- `sample_sizes` reports total, all-valid and excluded counts; raw `observations` are preserved.

Source — Experiment implementation. [experiments](tribunal/experiments.py) · [Verification](AUDIT_TRAIL.md#trb-07) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-08 Order effect

`order` permutes the same four arguments using seed plus trial index. Save each order and verdict, per-judge variation and agreement across trials, using the same valid-only rules and minimum sample size as stability.

Acceptance criteria:
- `n` validation and per-judge metric fields match TRB-07; `order_sensitive` is null unless at least 2 valid observations exist.
- Every row records its trial order and verdict strings (`INVALID` for invalid judge outputs); raw observations preserve attempts.
- Pairwise/all-judge agreement and `sample_sizes` exclude trials where the relevant judges are invalid.

Source — Experiment implementation. [experiments](tribunal/experiments.py) · [Verification](AUDIT_TRAIL.md#trb-08) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-09 Prompt ablation

`ablation` holds arguments and order fixed across `full`, `no_questions`, `name_only` and `bare` judge prompts. Record individual verdict distributions, valid-only majority/shift metrics, explicit ties/unavailable states, pooled bare counts and provenance. `bare` must be anonymous and identical across judge slots.

Acceptance criteria:
- Variant set is exactly `full`, `no_questions`, `name_only`, `bare`; invalid repetition counts raise `ValueError`.
- `bare` model-visible system prompt is identical for all three judge slots and contains no philosopher/school identity, profile books/principles, judge identifiers or role markers; routing is out-of-band.
- Majority uses valid observations only (at least 2); a tie reports no majority with status `tie`; insufficient valid data reports `unavailable`. Shift from full majority is null when full has no majority or insufficient valid data.
- Output records schema v2, `reviewed: false`, `execution_mode`, `source_run_id`, `prompt_version`, hashes for all four variants, min valid observations, raw per-judge observations and pooled bare counts/invalid count.
- Reports label legacy artifacts as legacy/unreviewed and preserve raw recorded values without silently reinterpreting them.

Source — Experiment implementation. [experiments](tribunal/experiments.py) · [prompts](tribunal/prompts.py) · [report](tribunal/report.py) · [Verification](AUDIT_TRAIL.md#trb-09) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-10 Persona fidelity

`persona` grades valid outputs against role-specific rubric IDs. Record per-item pass counts and failure examples, grader model and per-run grading. Support advocate-only grading.

Acceptance criteria:
- Rubric IDs per role are validated exactly; each output yields pass counts/rates per item; failed/invalid grading calls are excluded from aggregates and preserved sanitized in `raw`.
- Output includes schema v2 provenance: evaluator model, evaluator provenance (execution mode, prompt version/hash, sanitized client snapshot), source run provenance, generator models, same-model warning when applicable and human-review recommendation.
- Per-agent `n` outputs and failed grading count are reported; grader limitations are stated in Markdown.

Source — Evaluation implementation. [evals](tribunal/evals.py) · [Verification](AUDIT_TRAIL.md#trb-10) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-11 Fact discipline

`facts` classifies claims as record, series-supported, labeled guess, unlabeled guess, invented, out-of-bounds or hindsight. Aggregate the last four as problem claims and report keyword warnings separately.

Acceptance criteria:
- Validator requires a non-empty `claim` string, a category from the seven-value set and a non-empty `note` for non-record claims.
- Aggregates record `n_outputs`, category counts, `problem_claims`, `problem_rate`, keyword warnings and examples; failed grading calls are excluded and preserved in `raw`.
- Output includes the same schema-v2 evaluator/source provenance, same-model warning and human-review limitation as TRB-10; Markdown includes outputs, same-model warning and keyword-scan caveat.

Source — Evaluation implementation. [evals](tribunal/evals.py) · [Verification](AUDIT_TRAIL.md#trb-11) · Turn 02 regression tests in [test_turn02_regressions.py](tests/test_turn02_regressions.py)

## TRB-12 Web execution

The Streamlit interface starts a live run only after explicit live-provider selection and a separate confirmation checkbox, and respects server-side call limits and bounded retries. Opening or navigating pages makes no model call. A failed live run is reported as failed with sanitized partial audit evidence and is never silently replaced by mock output. An always-available, clearly labelled offline mock demonstration runs only from its own explicit button. Completed and failed audit artifacts remain available for report/ZIP/JSON downloads during the session after navigation and reruns.

Acceptance criteria:
- Initial render makes no model call; live provider is requested only after explicit provider selection and confirmation; failure exposes sanitized partial evidence without completed reports; the offline mock demonstration is clearly labelled and never silently substituted; rerun does not call a model again.
- On failure, sanitized partial audit artifacts can be downloaded via the audit ZIP and available artifact downloads; completed report, result JSON and audit artifacts are downloadable in-session.
- Mock/curated output is labelled synthetic/prewritten with zero provider calls and unavailable token/cost metadata; the read-only recorded trial replay renders only leader-approved sanitized completed live fixtures (or an honest empty/import state) without model calls or server paths.
- No deployment secrets are displayed and `.env`/cloud secrets are loaded only by the client configuration path.

Source — Implementation. [streamlit_app.py](streamlit_app.py), [tribunal/ui/](tribunal/ui/) · [Turn 04B verification](docs/verification/turn-04b.md) · [Original provider-selection entry](AUDIT_TRAIL.md#streamlit-provider-selection)

---

## Proposed engineering enhancements

The following TRB-13–TRB-24 requirements are **proposed engineering enhancements**. They extend the course application for auditability, research, deployment and accessibility. They are not official case-pack requirements. Turn 03 implemented the runtime auditability subset and Turn 04 implemented the interactive six-section UI, research dashboard, local safeguards, expanded audit downloads and scripted responsive checks; remaining gaps are identified in each heading and in [docs/requirements-traceability.md](docs/requirements-traceability.md).

## TRB-13 Exact runtime context capture (proposed)

Capture the exact model-visible system/user messages, prompt variant/version/hash and effective settings used for every live or mock call in a content-addressed record separate from mutable templates.

Acceptance criteria:
- Every call record contains SHA-256 hashes and exact text of system/user messages, model, temperature, token limits, execution mode and timestamp.
- Historical artifacts remain readable; missing captures are labeled unavailable, never reconstructed as fact.
- A fixture test verifies reconstruction from capture without importing current prompt builders.

Current status: **Implemented in Turn 03.** New runs capture exact sanitized model-visible system/user inputs, prompt/config hashes and live request-hash verification in `context.json`; historical artifacts remain unbackfilled.

## TRB-14 Model call logging (proposed)

Log per-call lifecycle events (request start, response/error, retry index, duration, token usage/category, validation/review outcome) with redaction and safe persistence.

Acceptance criteria:
- Logs correlate calls by run/trial/stage/agent/attempt and include timestamp, duration, outcome and sanitized error category.
- No API keys, authorization headers or raw provider response bodies appear in logs; a redaction test covers all log paths.
- Log writing failure cannot silently mark an incomplete case successful.

Current status: **Implemented in Turn 03.** New runs write an append-only sanitized `call_log.jsonl` with stage/agent/attempt lifecycle, durations, outcomes, usage when reported and sanitized error categories.

## TRB-15 Context isolation verification (proposed)

Provide runtime and automated verification that each agent sees only its permitted context (advocates: own profile + charge sheet; judges: charge sheet + all four arguments + own lens; no cross-agent drafts/rulings).

Acceptance criteria:
- Automated tests assert advocate user messages are identical/shared, systems distinct and side-isolated; judge user messages are identical, ordered and exclude other rulings/identity in bare mode.
- A verification report/attestation records the hash of isolated contexts for each run.

Current status: **Implemented in Turn 03 (deterministic checks only).** `isolation_report.json` records ISO-01–ISO-09 against captured contexts; these checks do not prove internal model independence or semantic fairness.

## TRB-16 Evidence traceability (proposed)

Map each factual/predictive claim and cited fact ID to its source (record F1–F8, series event or labeled guess) and surface unsupported claims for semantic review.

Acceptance criteria:
- Each reason/point claim carries machine-readable support links to fact IDs or explicit labeled-guess/uncertainty status; invalid/missing links fail validation.
- An evidence report lists unsupported or out-of-bounds candidate claims with reviewer disposition.
- Deterministic checks remain explicitly unable to prove semantic support without review.

Current status: **Implemented in Turn 03 (deterministic trace only).** `evidence_trace.json` maps F1–F8 citations and reverse claim lookup with validity/label flags; semantic support remains unverified and requires human review.

## TRB-17 Evaluation validity (proposed)

Ensure evaluation metrics distinguish valid/invalid grading observations, report effective sample sizes, warn on same-model generator/evaluator, and calibrate graders against independent human labels.

Acceptance criteria:
- Invalid observations are excluded from all rates/agreement/majority, explicit unavailable/tie states are emitted, and raw records are retained.
- Evaluation artifacts record generator/evaluator models, prompt hashes, execution mode, reviewed status and warnings; same-model cases warn and recommend human checking.
- A documented calibration set with human labels reports agreement and uncertainty; no unlabeled claim of grader accuracy is made.

Current status: **Partially implemented (Turns 02–03).** Valid-only metrics, provenance/same-model warnings, claim validation and blank human-calibration templates exist; no human labels or grader-accuracy ground truth are recorded.

## TRB-18 Interactive courtroom (proposed)

Offer an interactive web courtroom where an operator can inspect role inputs, pause between stages, review findings, request revisions and run mock or live stages explicitly.

Acceptance criteria:
- Operator can view/approve each draft before judges run; approval/rejection and edits are recorded with timestamps and provenance.
- No stage auto-executes live calls without explicit confirmation; failed review blocks publication.
- Accessibility and responsive checks pass the TRB-24 criteria for new controls.

Current status: **Proposed — partially implemented in Turn 04, refined in Turn 04B.** Six-section UI, real progress events, a clearly labelled curated synthetic offline demonstration, interactive evidence with descriptive titles, and separate judicial panels are verified offline. The Live Courtroom also provides read-only replay for leader-approved sanitized completed live fixtures (empty honest registry by default). Live verification, manual per-draft approve/reject editing, a recorded fixture and production accessibility checks remain unimplemented.

## TRB-19 Research dashboard (proposed)

Provide a dashboard summarizing stability, order effect, ablation, persona and fact-discipline results across saved runs with sample sizes, invalid/excluded counts, provenance labels and legacy warnings.

Acceptance criteria:
- Dashboard reads saved artifacts without mutating them; displays valid/effective/excluded/total counts and unavailable/tie statuses.
- Legacy/unreviewed and same-model evaluation artifacts are visibly labeled; no merged official verdict is shown.
- Charts/tables support accessible text equivalents and exportable raw data references.

Current status: **Proposed — implemented in Turn 04 as a read-only dashboard, hardened in Turn 04B.** Plotly charts and JSON/text expanders read compatible schema-v2 artifacts with legacy/unreviewed labels, experiment/model/sample/provenance metadata and no absolute server paths; discovery is restricted to server-approved read-only roots with containment, symlink, size and depth bounds. An explicit synthetic mock demo is displayed separately and never combined with saved measurements. No UI-launched live experiment batches and no formal WCAG audit.

## TRB-20 Runtime failure handling (proposed)

Make failure handling comprehensive across CLI, web, pipeline, client and evaluation paths: sanitized error categories, persisted partial records, explicit retry/exhaustion status, safe UI recovery and no credential/body leakage.

Acceptance criteria:
- Advocate, judge, reviewer and evaluator provider failures persist partial sanitized attempt records with stage/agent/trial/attempt/timestamp/error_category/retry_status/validation_outcome.
- Incomplete cases never write `results.json`/`report.md` and never present as successful; retries are bounded and exhausted status explicit.
- Error messages/saved artifacts contain no keys, Authorization headers or provider response bodies; HTTP/config repr tests pass.

Current status: **Proposed — partially implemented (Turns 02–04).** Sanitized partial failure records, bounded limits/call budget, failed-run audit downloads and UI failure states are verified offline; live network failure behavior and resumable/richer operator recovery are not.

## TRB-21 Public deployment safeguards (proposed)

Add safeguards for public Streamlit/cloud deployment: authentication/allow-list, rate limiting, cost/token caps, explicit live-provider consent and secret management verification.

Acceptance criteria:
- Unauthorized visitors cannot trigger live paid model calls; configured rate/cost limits are enforced and logged.
- Secrets are supplied only via deployment secret store/environment, never client-side or repository files; startup check refuses missing/unsafe live config.
- A deployment checklist records verified settings without exposing secret values.

Current status: **Proposed — partially implemented in Turn 04, refined in Turn 04B.** Explicit provider selection, live confirmation, server-side call limits, bounded retries, batch-script guards, secret-file ignores and removal of free-form server directory input (server-approved research allow-list only) exist locally; authentication/allow-listing, per-user rate/cost limiting and cloud secret-store verification are not implemented.

## TRB-22 Reproducibility and versioning (proposed)

Version code, prompts, models and artifact schemas so a saved run can be reproduced or its differences explained.

Acceptance criteria:
- New artifacts record schema version, prompt version/hash, model ids, execution mode, sanitized provider config, and repository commit/worktree content hash when available.
- Historical artifacts without commit/payload capture are flagged as limited rather than backfilled.
- A documented command reproduces mock outputs deterministically; live differences are reported as such.

Current status: **Proposed — partially implemented (Turns 02–04).** Schema-v2 provenance, prompt/context hashes, manifest checksums and Turn 04 `execution_limits`/`model_calls_reserved` are recorded; commit/model-revision pinning and deterministic live reproduction are not implemented.

## TRB-23 Downloadable audit bundle (proposed)

Provide a single downloadable archive containing the run aggregate, per-role records/attempts, reports, prompt provenance and manifest with checksums, with sanitized failures included.

Acceptance criteria:
- Bundle contains named files, schema/provenance manifest and SHA-256 checksums; verifier confirms integrity.
- Failed/incomplete runs can export sanitized partial records without being labeled successful.
- No secrets/provider bodies appear in bundle contents or manifest.

Current status: **Implemented in Turns 03–04.** Manifest-checksummed whitelist ZIP bundles for completed and failed runs plus in-session individual artifact downloads (report, results, context, call log, evidence trace, isolation report, metrics, manifest) are verified offline; pattern-based redaction and browser-session-only storage remain limitations.

## TRB-24 Accessibility and responsive presentation (proposed)

Make the web interface and reports accessible and usable on small screens (keyboard navigation, semantic headings, contrast, text alternatives, responsive layout).

Acceptance criteria:
- Automated accessibility checks pass for primary screens with no critical violations; all interactive controls are keyboard reachable and labeled.
- Narrow viewport (e.g. 375px) preserves reading order and usable buttons without horizontal scrolling.
- Reports provide table alternatives or linearized content for screen readers.

Current status: **Proposed — partially implemented in Turn 04, refined in Turn 04B.** Theme, focus styles, HTML escaping and scripted Playwright desktop 1440×1250 / mobile 390×844 checks with zero overflow/page errors in all six sections are recorded in Turn 04B verification; no formal axe/WCAG or screen-reader audit has been run.

## Turn 06 — Public free-only execution and UI corrections

Add a disabled-by-default, server-side public OpenRouter free lane separate from the private
Gemini live provider, plus UI navigation and progress corrections.

Acceptance criteria:
- Public free execution is enabled only by `TRIBUNAL_PUBLIC_FREE_ENABLED=true`; the model must be
  `openrouter/free` or an administrator-approved `vendor/model:free`; the reused key is
  `OPENROUTER_API_KEY`; any conflicting endpoint override is rejected.
- Free-only rules are enforced at the configuration boundary and at the outbound request
  boundary: official OpenRouter endpoint only, no paid models, no arbitrary endpoints, no
  browser overrides, no Gemini/generic OpenAI credential inheritance and no automatic paid
  fallback.
- Explicit confirmation is required; one concurrent public trial per process; a shared
  15 outbound requests per 60 seconds window; per-session cooldown (300 s default); bounded
  per-trial call budget (default 24), one HTTP attempt per invocation, bounded corrective
  retries (default 2) and a 300-second maximum trial duration.
- Readiness is checked at rendering and immediately before execution with statuses
  `Ready`, `Configuration required`, `Temporarily unavailable`, `Quota exhausted`,
  `Trial already running` and `Confirmation required`.
- Requested model vs responding model are recorded (router-selected vs fixed model) in call
  logs, audit metrics and research metadata.
- UI corrections: Start new trial resets the session and opens the Live Courtroom
  configuration; Explore evidence opens a dedicated evidence browser; evidence citation
  buttons resolve the underlying agreed fact immediately; research experiment selection
  filters charts; the private run button reflects backend readiness; prompts are concise
  without removing mandatory case-pack information.

Current status: **Implemented and verified offline (mocked HTTP, synthetic keys, AppTest and
scripted browser checks); online OpenRouter behavior, real model identity and deployment
Secrets remain unverified.**

## Turn 07A — Dual-version execution and role-based model routing

Run the same seven-agent case in two execution versions that differ **only** in participant
model assignment, behind one pipeline, one set of case assets and one validation/review path.

Accept criteria:
- Two versions behind one contract: `single_llm` assigns exactly one explicitly selected model
  to all seven participants (`jon`, `tyrion`, `daenerys`, `grey_worm`, `kant`, `mill`,
  `arendt`); `multi_llm` assigns exactly seven explicitly selected models, one distinct model
  per participant.
- The assignment is validated centrally: duplicate, missing, unknown and malformed identifiers
  are rejected with a sanitized non-retryable configuration error, and automatic routing
  selectors that cannot guarantee model identity (for example `openrouter/free`, `auto`,
  `default`, `latest`, `*`) are rejected. No model identifier set is hardcoded.
- Role-based routing extends the existing provider abstraction: one client serves every
  participant by selecting the participant from the out-of-band call route; generation and
  repair use that participant's model. A participant that cannot be configured raises instead
  of silently falling back to another participant's model; there is no paid or provider
  fallback.
- Requested and actual responding models are recorded per call; an unexpected responding model
  is detected, recorded as an identity violation and, in strict mode, refused. Unreported
  identity (mock/curated clients) is distinct from a mismatch.
- Model-assignment metadata never appears in model-visible prompts. Prompt content and prompt
  hashes are identical across the two versions; only the recorded assignment differs.
- The auxiliary reviewer/grader model is configured separately and is never counted as one of
  the seven participant models; `multi_llm` requires it explicitly, `single_llm` defaults it to
  the single selected model.
- Output formats, case assets, profiles, evidence rules, context isolation, structural
  validation, assignment review, repair and research methodology are unchanged; run artifacts
  gain a `model_routing` block only when a routed client is used, and historical artifacts
  remain readable and unmodified.
- CLI `run` supports `--execution-version`, `--model-<participant>` and `--reviewer-model`;
  a rejected assignment creates no output directory. Omitting `--execution-version` preserves
  the legacy command.

Current status: **Implemented and verified offline in Turn 07A** (191 passing tests, mock CLI
smoke for both versions, equal prompt hashes across versions, no live calls). Streamlit UI
selection of the version, cross-version research comparison and final deployment are later
phases; live provider identity and billing behavior remain unverified.

## Turn 07B — Public free-only dual-version execution

Run both execution versions through the server-side public OpenRouter free-only lane behind
one shared trial, without hardcoding live free-model identifiers or claiming provider
availability.

Accept criteria:
- One public lane serves both versions; Version 1 reads `TRIBUNAL_PUBLIC_SINGLE_MODEL` (one
  fixed `vendor/model:free` for all seven participants) and Version 2 reads
  `TRIBUNAL_PUBLIC_MODEL_JON/TYRION/DAENERYS/GREY_WORM/KANT/MILL/ARENDT` (seven distinct
  fixed `vendor/model:free` identifiers). `TRIBUNAL_PUBLIC_REVIEWER_MODEL` is explicit, fixed
  and identical across versions; it may reuse a participant model but is never an eighth
  participant.
- Rejected configuration: `openrouter/free`, automatic routing selectors, wildcards, paid
  model identifiers, placeholders, malformed identifiers, arbitrary `TRIBUNAL_BASE_URL`,
  browser-supplied overrides, missing participant assignments, missing reviewer model, and
  canonically-duplicate Version 2 models. An incomplete Version 2 never disables a correct
  Version 1, and vice versa. No live free-model availability is invented.
- One shared trial lease, call budget, deadline, 15-requests-per-60-seconds window, cooldown,
  provider backoff and concurrency guard serves all seven participants plus the reviewer;
  `quota.reserve` is atomic and leases are released on success, failure, timeout and exception.
  Quota is never multiplied by seven or eight.
- Per-call requested-vs-responding model identity is canonicalized (case, separator and
  `:free`/`:nitro` variants collapse; documented aliases are applied). Aggregate identity
  status is `VERIFIED`, `UNVERIFIED`, `FAILED` or `NOT_APPLICABLE`; a missing responding model
  never verifies; an unexpected responding model fails closed under strict enforcement;
  mock/curated clients report `NOT_APPLICABLE`; reviewer identity is tracked separately.
- Version-aware readiness (`single_llm` and `multi_llm` assessed independently) makes zero
  network calls, reports sanitized reasons (`Configuration required`, `Confirmation required`,
  `Trial already running`, `Cooldown active`, `Quota exhausted`, `Temporarily unavailable`,
  `Ready`), never claims provider availability without evidence, and exposes a clean backend
  interface for the Turn 07C Streamlit version selector.
- Audit/provenance capture execution version, participant-to-model mapping, reviewer model,
  requested/responding identities, aggregate identity status, distinct requested/verified
  participant counts, shared-quota consumption, retry/failure counts, elapsed time,
  provider-reported token usage (never estimated), prompt version/hashes and validation/review
  outcomes in context, call log, metrics, manifest and report. Failed runs preserve partial
  audit evidence without `results.json`/`report.md`; no completed artifacts are published for
  incomplete trials. API keys never appear in artifacts.
- Everything else (case facts, profiles, prompts, evidence rules, validation, review, output
  formats, research methodology) is identical between versions; prompt hashes match for
  equivalent inputs.

Current status: **Implemented and verified offline in Turn 07B** (239 passing tests including
48 Turn 07B regressions, mock CLI smoke for both versions with separate verdicts,
shared-quota and identity-verification coverage, version-aware readiness, Streamlit AppTests,
no live calls). Live provider execution, real cross-vendor identity and Streamlit UI version
selection (Turn 07C) remain unverified offline.

## Turn 07C verification status

The interactive version selector is implemented with independent in-session result and audit-bundle preservation. Offline verification passed 21 targeted tests and 260 tests in each of two full runs. Live provider and browser verification remain outside the evidence.

## Turn 07D — controlled cross-version research dashboard

The Research Lab may compare completed Version 1 and Version 2 session records using
recorded provenance and audit metrics only. Comparisons must preserve each judge's verdict,
identify comparability and missing evidence, separate synthetic from live execution, and
avoid causal, quality, significance, or generalization claims. Downloaded comparison
artifacts are sanitized and session-derived; arbitrary filesystem paths are not accepted.

## Turn 07E contract corrections

Cross-version comparison consumes the actual pipeline schema: aggregate identity status,
requested and verified distinct participant counts, seven-role assignments, advocate order,
and audit `counts`. Version 1 and Version 2 mappings are structurally validated. Missing
measurements are not converted to zero, and incomplete evidence is disclosed.

## Turn 08A — live provider failure handling

Provider failures must remain distinct from academic validation rejection. Safe categories
include authentication, credits, model identifier, request, policy, rate limit, capacity,
HTTP server, network, timeout, malformed/empty response, token exhaustion, identity mismatch,
and validation rejection. Public-free administrators may configure token budget, request
(timeout 1–120 seconds), and trial timeout (1–600 seconds) within validated bounds.

## Turn 08E — reviewer and targeted-repair reliability

Reviewers must return actionable violations only. Structured findings use exact paths and
required corrections; malformed or contradictory review output is not approval. Explicit
successful observations are not violations. Targeted corrections preserve unaffected fields,
revalidate the complete draft, and require a fresh review under existing shared call limits.

## Turn 08F — final reviewer correction

Reviewer success classification requires explicit affirmative language and cannot be inferred
from substrings. Targeted repair planning preserves safe existing editable leaf/list paths,
rejects nonexistent, broad, protected, duplicate, or overlapping paths, and never converts
unresolved objections into approval.

## Turn 09A submission workflow

The professor-mandated user submission step is implemented as an application workflow.
The JSON representation is an implementation choice, not a claim about the course format.
Only the canonical TRB-JS-001 sheet is accepted for academic execution; uploaded content
is validated and never treated as executable instructions.

## Turn 09B.1 enforcement

Academic execution requires a valid submitted charge-sheet record matching the canonical
TRB-JS-001 content hash before provider construction. Submission changes invalidate stale
confirmation; reset is a UI-only state transition and preserves completed trial evidence.

## Turn 09B.2 portable evidence

Audit bundles imported by users are bounded, allowlisted, checksum-checked and read-only.
They are labelled user-imported and untrusted. Imported evidence cannot restore credentials,
execution permissions or quota state and does not establish provider authenticity.

## Turn 09C academic routing

The public free execution action dispatches the selected academic version. Version 1 uses
one routed participant model and Version 2 requires seven distinct configured participant
models; unsupported private configurations are disabled rather than presented as valid.

## Turn 10A reliability

A targeted repair response that is instead a recognizable complete draft is treated only as
a candidate for complete strict validation and fresh assignment review. It is never silently
approved or merged without validation.

## Turn 10C semantic reviewer boundary

Deterministic validation owns JSON structure, required fields, types and cardinality. The
semantic reviewer evaluates evidence, labels, restrictions, persona and substantive
completeness, and must assess only the current validated draft.

## Turn 10D standard academic execution

Standard academic execution generates four independent advocate outputs and three independent
judgments with strict deterministic validation and no auxiliary semantic reviewer calls.
Enhanced semantic review is optional and must not be confused with standard controlled runs.

## Turn 10D.1 verification status

Completed standard academic results are structurally validated but not semantically reviewed
and therefore record `reviewed: false`. This does not make a structurally complete run failed.
Enhanced semantic runs retain their reviewer status.

## Turn 10E judicial question mapping

Full-profile judge outputs may identify the five assigned questions by stable judge-specific
IDs. The validator reconstructs canonical question text from `profiles.py`; legacy exact-text
outputs remain supported and paraphrases are not canonical.

Turn 10H is a bounded deployment option and does not alter the academic charge sheet, prompts, validators, independent verdicts or Version 1 free-only policy.
