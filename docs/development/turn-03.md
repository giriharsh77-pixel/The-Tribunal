# Build Turn 03 — Runtime auditability

## Objective

Make every Tribunal execution independently inspectable, traceable and reproducible where
possible, while preserving the seven-agent protocol, separate verdicts, fail-closed review
gates, valid-only experiment correctness, Python standard-library runtime and historical
`runs/` artifacts.

## Requirements and implemented work

- **TRB-13 Exact runtime context capture.** `tribunal/audit.py` and the invocation boundary in
  `tribunal/pipeline.py` persist `context.json` from actual sanitized system/user inputs per
  call, with trial/call IDs, stage, attempt, parent call ID, prompt version/variant, model,
  provider, execution mode, generation settings, hashes and provider-request hash verification.
  Live request hashes come from the actual sanitized HTTP payload via `llm.py` observer hooks;
  hidden reasoning fields are dropped and never persisted.
- **TRB-14 Model call logging.** `call_log.jsonl` is appended incrementally for generation,
  review, repair and retry attempts, including provider failures and retry exhaustion. Each line
  records UTC start/end timestamps, monotonic duration, status, actual/available usage, validation
  and review outcomes, retry status, sanitized error category, public output text and linked
  review call IDs. Unknown usage stays `null` with `usage_available: false`; cost is unavailable
  unless explicit operator pricing is supplied.
- **TRB-15 Context isolation verification.** `inspect_context_isolation` deterministically emits
  `isolation_report.json` with checks ISO-01–ISO-09 over captured contexts and provenance: shared
  charge sheet, own advocate profiles, no cross-advocate output exposure, identical ordered judge
  inputs, own judge profiles, no cross-judge ruling exposure, reviewer assignment/input/draft
  boundary, fresh trial/call IDs (no previous-trial reuse), and identity-free anonymous bare
  ablation prompts. Checks report `PASS`/`FAIL`/`UNVERIFIED` with evidence, call IDs and failure
  explanations, plus explicit limitations.
- **TRB-16 Evidence traceability.** `build_evidence_trace` emits `evidence_trace.json` from actual
  structured arguments/judicial reasons with F1–F8 entries (original fact, source, citing agents,
  referencing argument points/judicial reasons, frequency, relevant call IDs) and reverse lookup
  indexes. It distinguishes valid/invalid/uncited fact IDs, keeps semantic support explicitly
  `unverified`, preserves prediction/assumption/counterfactual label analysis, and marks partial
  failed-run traces.
- **TRB-17 Evaluation validity.** `tribunal/calibration.py` provides claim-support and
  persona-fidelity human-calibration templates; human fields stay empty (`pending_human_review`)
  until `record_human_review`, agreement metrics stay unavailable until labels exist, and
  model/deterministic evaluations are never treated as human ground truth.
- **TRB-22 Reproducibility.** `metrics.json` separates total wall time, summed provider-call time
  and application overhead, counts calls/retries/failures/validation/review outcomes, per-agent
  timings, reported tokens, citation metrics and isolation summary. `manifest.json` records app
  version, best-effort git state, charge-sheet/profile/prompt hashes, sanitized model config, seed,
  advocate order, review status, status and SHA-256 checksums for all whitelisted artifacts except
  itself. `verify_manifest()` checks integrity/missing/modified files and flags legacy runs.
  Checksums prove artifact integrity, not deterministic live generation.
- **TRB-23 Downloadable audit bundle.** `tribunal/audit_bundle.py` builds safe ZIP archives of
  whitelisted audit artifacts and individual role records for completed and failed runs, excluding
  symlinks, unrelated files and traversal paths. `streamlit_app.py` preserves bundle bytes in
  session state before temporary directory cleanup and offers a ZIP download without UI redesign.
- **Progress events.** Optional `on_event` callbacks emit `trial_started`, `agent_started`,
  `generation_completed`, `validation_completed`, `review_started`, `review_completed`,
  `retry_started`, `agent_completed`, `judge_stage_started`, `trial_completed` and `trial_failed`
  with sanitized payloads, without coupling the runtime to Streamlit.
- **Failure behavior.** Provider failures and validation/review exhaustion persist available
  audit artifacts and partial role records, preserve sanitized error categories, withholds
  `results.json` and `report.md`, and still finalize bundle artifacts so failed runs are auditable.

## Files created or modified

Created:

- `tribunal/audit.py` — `TrialAudit`, context/call-log capture, finalization, helpers re-export.
- `tribunal/audit_analysis.py` — isolation checks, evidence trace, metrics computation.
- `tribunal/audit_bundle.py` — manifest checksums/verification and safe ZIP export.
- `tribunal/calibration.py` — human calibration templates, record and agreement metrics.
- `tests/test_turn03_runtime_audit.py` — 15 failing-first runtime/audit regression tests.
- `tests/test_turn03_isolation_evidence.py` — 6 failing-first isolation/evidence tests.
- `docs/runtime-audit.md` — artifact schemas, execution flow, limits and verification commands.

Modified:

- `tribunal/llm.py` — invocation observer hooks, provider metadata, sanitizer hardening for
  hidden reasoning keys and JSON-safe credential redaction.
- `tribunal/pipeline.py` — unique trial/call IDs, audit lifecycle integration, incremental
  attempts/review/retry logging, progress events, finalization and failure-withhold behavior.
- `streamlit_app.py` — `llm.make_client` lookup, session-state audit ZIP preservation and
  download button.
- `README.md`, `CONTEXT.md`, `AUDIT_TRAIL.md`, `docs/requirements-traceability.md`,
  `docs/development/turn-03.md`, `docs/verification/turn-03.md` — behavior, evidence and
  limitations.

## Failing-first evidence and test corrections

The two regression test modules were written before implementation. Genuine red baseline:

- `tests/test_turn03_isolation_evidence.py` failed collection with
  `ModuleNotFoundError: No module named 'tribunal.audit'` (`/tmp/turn03_red.log`).
- `tests/test_turn03_runtime_audit.py` failed `14 failed, 1 passed in 1.48s` because
  `tribunal.audit` and Streamlit `audit_bundle` state were absent (`/tmp/turn03_red_runtime.log`).

During implementation, three defects in the newly written regression expectations were corrected
without weakening the requirements: the progress-event assertion had its comparison direction
inverted (now verifies `judge_stage_started` precedes judge `agent_started` events), the evidence
trace test expected the single fact `["F2"]` where the deterministic `MockClient` judge fixture
actually cites `["F2", "F6"]`, and the generation call-log assertion required the parent call ID in
`review_call_ids`. These corrections are recorded in the verification document.

## Remaining limitations and work

- Live model compliance, substantive quality of arguments/rulings, review accuracy and provider
  behavior remain unverified by offline tests; no live outputs are used as evidence.
- Deterministic redaction is pattern-based and cannot guarantee capture of arbitrary private text;
  semantic support remains `unverified` pending human review.
- The manifest records best-effort local git state during uncommitted work; no commits or pushes
  were requested or made. Historical `runs/` artifacts predate Turn 03 and remain legacy.
- Human calibration templates have no recorded human labels; agreement and grader accuracy remain
  unavailable.
- Proposed TRB-18–TRB-21 and TRB-24 work (interactive courtroom, research dashboard, deployment
  safeguards, accessibility/responsive audit) is not part of Turn 03.
- One offline batch smoke invocation accidentally omitted `EXTRA="--provider mock"`, so it
  attempted the locally configured provider and produced temporary outputs outside the project;
  the command was terminated, the temporary directory was deleted, and its outputs were not used
  as verification evidence. No credentials were printed or persisted in project artifacts. A
  subsequent explicitly mock-only batch completed cleanly.
