# Build Turn 02 — Verification record

[Specification](../../SPECIFICATION.md) · [Project context](../../CONTEXT.md) · [Audit trail](../../AUDIT_TRAIL.md) · [Traceability](../requirements-traceability.md) · [Development log](../development/turn-02.md)

Verified on 2026-12-22 from the project root on branch `main` (base commit `98d1129`,
uncommitted Turn 02 working tree; no commits or pushes were made). Python 3.14.6
(miniconda `python`). Every check below was offline: mock or scripted clients only, no
live provider calls, no `.env` read, no network access.

## Historical artifact baseline

Before any Turn 02 edits, the 137 files under `runs/` (ignored by Git) were hashed:
`sha256sum` snapshot at `/tmp/tribunal_runs_before.sha256`. After all edits and smoke runs:

```sh
sha256sum -c /tmp/tribunal_runs_before.sha256 > /tmp/turn02_hash_check.log 2>&1
# exit code 0; 137 lines "OK"
```

No historical run, experiment or evaluation artifact was modified, rewritten or deleted.
All new smoke output used fresh temporary directories outside `runs/`.

## Failing-first regression run (red)

New failing regression tests were added in `tests/test_turn02_regressions.py` before the
implementations were corrected and run against the unmodified code:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
# 29 failed, 15 passed in 0.65s
```

The log is preserved at `/tmp/turn02_red.log` (ephemeral temp storage; failure list
reproduced below). The baseline suite before Turn 02 had 14 passing tests; at red time
15 passed = those 14 plus `test_validator_field_types_empty_strings_verdicts_and_closing`,
a narrow regression over already-present field checks. The other 29 collected new cases
failed:

- Experimental correctness: `test_invalid_judge_never_stable_or_agreement`,
  `test_pairwise_and_all_agreement_use_only_valid_trials`,
  `test_single_valid_observation_is_explicitly_unavailable`,
  `test_experiments_reject_invalid_repetition_counts` (6 parametrized cases: `0`, `-1`,
  `-5`, `True`, `1.5`, `3`),
  `test_order_effect_metrics_exclude_invalid_and_keep_raw_rows`,
  `test_ablation_invalid_excluded_and_no_invalid_majority`,
  `test_ablation_majority_tie_is_explicit`,
  `test_ablation_new_variants_metadata_and_raw_observations`,
  `test_legacy_ablation_report_is_labeled_not_reinterpreted`.
- Prompt anonymity and clean messages: `test_bare_prompt_is_identical_across_judges_and_identity_free`,
  `test_model_visible_messages_are_clean_and_independent`,
  `test_live_payload_contains_clean_messages`.
- Failure persistence and sanitization:
  `test_advocate_provider_failure_persists_partial_records`,
  `test_judge_provider_failure_persists_partial_records`,
  `test_reviewer_provider_failure_preserves_attempts`,
  `test_retry_exhaustion_records_metadata`,
  `test_evaluation_provider_failure_persists_sanitized_attempts`,
  `test_provider_http_errors_redact_body_and_config_repr_hides_key`.
- Evidence/validation and evaluation provenance:
  `test_validator_handles_nested_and_malformed_evidence_values`,
  `test_position_sentence_check_handles_abbreviations_and_newlines`,
  `test_evidence_policy_exception_restored_and_warnings`,
  `test_evidence_instructions_and_arendt_guidance_present`,
  `test_evaluation_provenance_and_same_model_warning`.
- Context/traceability documents: `test_context_and_traceability_documents`.

## Final offline test suite (green)

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
# 44 passed in 0.39s
```

- `tests/test_pipeline.py`: 14 collected baseline tests (unchanged behavior assertions;
  only obsolete clean-prompt/variant hooks adjusted: judge ablation variants now include
  `name_only`, prompt-content assertions use the clean review instruction rather than a
  leaked `[ROLE:...]` marker).
- `tests/test_turn02_regressions.py`: 25 test functions, 30 collected cases (the invalid
  repetition-count test is parametrized 6 ways), all passing.
- Coverage includes success, validation rejection, retry exhaustion, advocate/judge/
  reviewer/evaluator provider failure persistence, sanitization, prompt anonymity,
  invalid observation handling, provenance warnings and legacy artifact labeling.

## Offline mock CLI smoke test

```sh
TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/run"
FIRST=$(ls -d "$TMP"/run/2* | sort | head -n 1)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal stability --provider mock --run "$FIRST" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal order --provider mock --run "$FIRST" -n 2 --seed 3
PYTHONDONTWRITEBYTECODE=1 python -m tribunal ablation --provider mock --run "$FIRST" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal persona --provider mock --runs "$TMP"/run/2* --out "$TMP/evals"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal facts --provider mock --runs "$TMP"/run/2* --out "$TMP/evals"
```

Observed (`RC=0`, temp directory `/private/.../turn02-final-smoke.O9I7I4`):

- Two mock runs saved (`20261222-002201-mock__mock-r01`, `...r02`), each with four
  advocate JSON records, three judge JSON records, `results.json` and `report.md`.
  Verdicts remained separate per judge and differed between runs
  (`r01`: NOT JUSTIFIED ×3; `r02`: NOT JUSTIFIED, NOT JUSTIFIED, JUSTIFIED).
- `stability`, `order_effect` and `ablation` wrote JSON/Markdown experiment pairs under
  the first run. Inspected `ablation.json`: `schema_version: 2`, `reviewed: false`,
  `prompt_variant: "ablation:full,no_questions,name_only,bare"`, all four variant keys
  present with prompt hashes; mock outputs are plumbing evidence only, not live results.
- `persona_fidelity` and `fact_discipline` wrote JSON/Markdown pairs to `$TMP/evals`,
  marked evals as generated offline against mock runs.

## Offline batch runner smoke test

```sh
TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 OUT="$TMP/exp" N_RUNS=2 REPS=1 ABL=1 \
  EXTRA="--provider mock" ./scripts/run_all.sh
# exit code 0
```

The batch completed all 6/6 steps (two mock case runs, stability, order effect,
ablation, persona fidelity, fact discipline) and wrote the expected run files,
experiment report pairs and evaluation report pairs under the temporary `OUT`
directory. No historical `runs/` path was touched.

## Defect-to-test mapping

| Defect / requirement | Regression coverage | Result |
|---|---|---|
| `INVALID` counted as valid/stable/agreement/majority; divide-by-zero; missing sample sizes | `test_invalid_judge_never_stable_or_agreement`, `test_pairwise_and_all_agreement_use_only_valid_trials`, `test_single_valid_observation_is_explicitly_unavailable`, `test_order_effect_metrics_exclude_invalid_and_keep_raw_rows`, `test_ablation_invalid_excluded_and_no_invalid_majority`, `test_ablation_majority_tie_is_explicit` | Pass |
| Non-positive/boolean/non-integer repetition counts accepted | `test_experiments_reject_invalid_repetition_counts` (6 cases) | Pass |
| Judge identity/slot marker leakage in prompts and ablation; lost out-of-band mock routing; fewer than four variants | `test_bare_prompt_is_identical_across_judges_and_identity_free`, `test_model_visible_messages_are_clean_and_independent`, `test_live_payload_contains_clean_messages`, `test_ablation_new_variants_metadata_and_raw_observations` | Pass |
| Partial role/review records lost on provider or validation failure; unsanitized HTTP error bodies / credentials | `test_advocate_provider_failure_persists_partial_records`, `test_judge_provider_failure_persists_partial_records`, `test_reviewer_provider_failure_preserves_attempts`, `test_retry_exhaustion_records_metadata`, `test_provider_http_errors_redact_body_and_config_repr_hides_key` | Pass |
| Evaluator failures lost/unsanitized; no evaluator/generator provenance; same-model warning missing | `test_evaluation_provider_failure_persists_sanitized_attempts`, `test_evaluation_provenance_and_same_model_warning` | Pass |
| Weak validation (nested/malformed fact IDs, field types, empty strings, invalid verdicts, closing length, position sentence, Arendt slogans, hindsight/subsequent-event markers); leader-exception sentence missing | `test_validator_handles_nested_and_malformed_evidence_values`, `test_validator_field_types_empty_strings_verdicts_and_closing`, `test_position_sentence_check_handles_abbreviations_and_newlines`, `test_evidence_policy_exception_restored_and_warnings`, `test_evidence_instructions_and_arendt_guidance_present` | Pass |
| Legacy artifacts without provenance silently reinterpreted | `test_legacy_ablation_report_is_labeled_not_reinterpreted` | Pass |
| Context/traceability documentation structure | `test_context_and_traceability_documents` | Pass |

## Verification boundaries and remaining limitations

- No live provider/model calls were made in Turn 02. HTTP client behavior was tested with
  local mocks only; actual provider responses, rate limits and model compliance are
  unverified.
- Streamlit UI behavior (TRB-12) retains its earlier AppTest evidence; the UI test suite
  was not rerun in this turn and no frontend behavior was changed.
- Deterministic validators and warning scanners are leads, not semantic proof; the
  assignment-aware review gate is mocked/scripted in tests. Detection accuracy on live
  model outputs remains unmeasured.
- Evaluations have no human-labeled calibration set; same-model generator/evaluator runs
  emit warnings only. Historical Gemini evaluations remain uncalibrated legacy artifacts.
- TRB-13–TRB-24 are proposed engineering enhancements; only the partial pieces listed in
  [requirements traceability](../requirements-traceability.md) exist. Exact per-call message/
  payload capture, unified call logging, runtime isolation attestations, human calibration,
  interactive courtroom, dashboard, public deployment safeguards, commit/model pinning,
  audit-bundle manifests and accessibility/responsive work remain open.
- No commit or push was made. The reproducible record is the working-tree diff against
  `98d1129` plus the commands and outputs above.
