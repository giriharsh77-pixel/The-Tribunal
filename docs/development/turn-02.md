# Build Turn 02 — Correctness and context engineering

## Objective

Resolve confirmed audit findings and establish a maintainable context engineering
structure while preserving the Python + Streamlit architecture, seven-agent protocol,
separate verdicts, offline verification and historical `runs/` artifacts.

## Scope and status

All ten planned tasks are implemented and verified offline; proposed engineering
enhancements (TRB-13–TRB-24) remain planned/partial and are not marked implemented.
No live model calls, no commits, no pushes, no secret exposure.

## Implemented changes

- **Experimental correctness** (`tribunal/experiments.py`, `tribunal/report.py`):
  `INVALID` observations are excluded from valid counts, stability, pairwise/all-judge
  agreement, joint patterns and ablation majority. Rates require at least 2 valid
  observations (`effective_n`), otherwise explicit unavailable states are emitted.
  Majority ties are explicit; invalid repetition counts raise `ValueError`; raw
  observations are preserved; `sample_sizes` records totals/valid/excluded. Reports
  render total/valid/invalid/excluded/effective counts and never merge verdicts.
- **Prompt anonymity and ablation** (`tribunal/prompts.py`, `tribunal/llm.py`,
  `tribunal/experiments.py`): model-visible messages contain no `[ROLE:...]` routing
  metadata; mock routing is out-of-band via context and `[ROLE:]` parsing is retained
  only as a direct legacy-mock fallback. Judge variants are `full`, `no_questions`,
  `name_only` and `bare`; the `bare` system prompt is identical for all judge slots and
  contains no philosopher identity, school, profile books/principles, judge identifiers
  or role markers. New experiment artifacts record variant metadata, prompt hashes and
  provenance.
- **Failure persistence and sanitization** (`tribunal/pipeline.py`, `tribunal/llm.py`,
  `tribunal/evals.py`): advocate, judge, reviewer and evaluator provider failures and
  validation exhaustion persist attempt metadata (`attempt`, `agent`, `stage`, `trial`,
  `timestamp`, `error_category`, `retry_status`, `validation_outcome`) and sanitized
  errors; partial role/review records are saved, review gates still fail closed and
  incomplete cases write neither `results.json` nor `report.md`. HTTP errors are reduced
  to status/host/category; credentials, authorization headers and provider response
  bodies are never persisted or printed; `LLMConfig` repr and snapshots omit the key.
- **Evidence boundaries and validation** (`tribunal/facts.py`, `tribunal/prompts.py`,
  `tribunal/validate.py`): restored the exercise-leader exception sentence while
  prohibited sources stay disabled unless explicitly authorized; made decision-time
  evidence precedence explicit (background/subsequent events are orientation only and
  must not justify the killing); required labels at the point where predictions,
  unverified motivations, assumptions and counterfactual alternatives appear; added
  concrete Arendt judgment/responsibility guidance. Validation rejects malformed/nested/
  non-string fact IDs, wrong field types, empty strings, invalid verdicts, closings over
  120 words and Arendt slogan use; warnings flag prohibited-source markers, hindsight/
  subsequent-event language and unlabeled prediction/counterfactual language.
  Deterministic warnings remain leads, not semantic proof.
- **Evaluation provenance** (`tribunal/provenance.py`, `tribunal/evals.py`,
  `tribunal/report.py`): schema-v2 artifacts record execution mode (`mock`/`live`),
  evaluator/generator models, prompt variant/version/hash, sanitized client snapshots,
  source run provenance (`reviewed: true` for normal cases, `reviewed: false` for
  experiments/evals), and a same-model generator/evaluator warning plus human-checking
  caveat. Legacy artifacts are labeled legacy/unreviewed rather than silently
  reinterpreted.
- **Context and traceability docs**: added concise root `AGENTS.md`; preserved concise
  `CLAUDE.md`; restructured `CONTEXT.md` to current state/decisions/limitations/next
  tasks; moved the historical 199-row file inventory to `docs/artifact_inventory.md`;
  extended `SPECIFICATION.md` with measurable criteria for TRB-01–TRB-12 and
  proposed TRB-13–TRB-24; added `docs/requirements-traceability.md`; updated README,
  audit trail and this log; recorded real command results in
  [verification](../verification/turn-02.md).
- **Tests** (`tests/test_turn02_regressions.py`, small hook updates in
  `tests/test_pipeline.py`): 25 new test functions (30 collected cases), written and
  recorded failing before fixes.

## Key decisions

1. Valid-only metrics, minimum 2 valid observations, explicit `tie`/`unavailable` states,
   preserved raw observations.
2. Out-of-band mock routing; fully anonymous identical `bare` prompt across judge slots;
   `name_only` retained as an intentional named-profile control.
3. Fail-closed review gates with partial sanitized persistence and no aggregate/output
   files for incomplete cases.
4. Schema v2 + provenance for new artifacts; legacy artifacts labeled, never rewritten.
5. Decision-time evidence precedence and explicit leader-authorization exception;
   deterministic scans only as warnings.

## Verification summary

- Failing-first red run: `29 failed, 15 passed in 0.65s` (`/tmp/turn02_red.log`).
- Final offline suite: `44 passed in 0.39s` (`PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`).
- Mock CLI and `scripts/run_all.sh` smoke checks passed in temporary directories; all
  137 historical `runs/` files matched their pre-edit SHA-256 hashes.
- Full commands, outputs and defect-to-test mapping: [Turn 02 verification](../verification/turn-02.md).

## Remaining limitations and next steps

- Live model compliance, provider behavior and semantic review accuracy are unmeasured
  offline; no live calls were made.
- No human-labeled calibration set; same-model evaluation warning is not calibration.
- Historical runs lack exact prompt/request capture and commit provenance.
- TRB-13–TRB-24 proposed work remains open as tracked in
  [requirements traceability](../requirements-traceability.md); recommended next build
  turn focuses on exact runtime context capture/call logging and human-labeled grader
  calibration.
