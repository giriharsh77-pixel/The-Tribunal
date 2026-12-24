# Turn 07 development record

Model provenance: this turn is performed in OpenCode with `opencode/mimo-v2.6-flash-free`
("MiMo-V2.6-Flash Free"). It replaces `openai/gpt-5.6-luna-fast` used for Turns 06B and 06C
because of previous coding-model quota limitations. The earlier attribution chain is preserved:
Turn 05B/05C recorded GPT-6.2 Astra, Turns 06B/06C recorded GPT-5.6 Luna Fast. No live calls,
secrets, historical-run edits, commits, pushes or deployments are permitted.

Phase 07A scope only: the shared model-assignment contract, role-based model routing, the two
execution versions behind one pipeline, and the Turn 06C admission-concession blocker. Streamlit
UI selection, cross-version research comparison and final deployment are later phases.

## Section 1 — Turn 06C admission blocker (admission IDs with their concessions)

The Turn 06C contract published each profile's admission IDs but not the concession that travels
with each ID, so a model could satisfy the ID list without stating the matching concession.

Completed:

- `tribunal/profiles.py` now defines `ADMISSION_CONCESSIONS` for all four advocates: one entry
  per admission ID, transcribed from that profile's `must_admit` card, in the same order as
  `validate.MANDATORY_ADMISSION_IDS`.
- `tribunal/prompts.py` publishes a `PROFILE ADMISSION CONTRACT` block listing every ID with its
  concession, validates the pairing at prompt-build time (mismatch raises instead of silently
  publishing an inconsistent contract), and `ADVOCATE_SCHEMA` now asks for
  `"one exact profile admission id from the contract above"`.
- `PROMPT_VERSION` is bumped to `turn-07a-v1`. Prompt hashes therefore change for this turn;
  plain and routed runs produced by the same code share identical hashes.
- Regressions in `tests/test_turn06c_contract.py`: pairing synchronized with the mandatory IDs
  and the profile cards, prompt publishes every ID with its concession, and `admissions`
  rejecting `null`, string, number, object and boolean values as well as a missing field.

Failing-first evidence: with the concession block removed (the pre-fix state) the new test
failed with `AssertionError: ('jon', 'unarmed')` (`1 failed, 5 passed`). The same tests pass
after the fix.

## Section 2 — shared model-assignment contract (`tribunal/routing.py`)

One contract covers both execution versions; only the assignment differs.

- Participants, fixed order: `jon`, `tyrion`, `daenerys`, `grey_worm`, `kant`, `mill`, `arendt`.
- `single_llm` (Version 1): exactly one explicit model identifier applied to all seven.
- `multi_llm` (Version 2): exactly seven explicit identifiers, one distinct model per
  participant. Duplicate, missing, unknown and malformed assignments are rejected with a
  sanitized, non-retryable `RoutingError` (`configuration_error`).
- Automatic routing selectors cannot guarantee which model answers and are rejected:
  `openrouter/free`, `openrouter/auto`, `auto`, `default`, `latest`, `best`, `any`, `random`,
  `router`, `*`, `vendor/free`, any identifier containing an `auto` segment, and similar
  policy names. A fixed variant that pins one model (`vendor/model:free`) stays allowed.
- Model identifiers must be trimmed, ≤160 characters, start and end alphanumeric, and use only
  letters, digits and `._:/-`.
- Provider families may not mix: an assignment may not combine mock and live providers.
- `ModelAssignment.to_record()` is the persisted contract (`execution_version`,
  `participant_models`, `participant_providers`, `distinct_participant_models`).

## Section 3 — role-based model routing

- `build_routed_client()` builds one client per participant eagerly, plus a separate reviewer
  client. A participant that cannot be configured raises `RoutingError`; it is never replaced by
  another participant's model and there is no silent provider fallback.
- `RoutedClient` selects the participant from the out-of-band route supplied by
  `invoke_client` (`("advocate", key)`, `("judge", key)`). Routing metadata never enters
  model-visible prompt text; prompts and prompt hashes are identical between versions.
- The auxiliary reviewer/grader lane is configured separately (`reviewer_model`, CLI
  `--reviewer-model`), is never part of the seven-assignment, and defaults to the single model
  only in `single_llm`. `multi_llm` requires it explicitly.
- Requested vs responding model identity is recorded per call on the audit observer
  (`requested_model`, `responding_model`, `model_identity`). Status is `match`, `mismatch`,
  `unreported` or `not_applicable`; unreported (mock/curated clients report no model) is
  distinct from a mismatch. With `identity_source="provider_reported"` the default is
  `TRIBUNAL_MODEL_IDENTITY_STRICT=true`: an unexpected responding model raises
  `model_identity_mismatch` instead of being accepted. `client_snapshot` and the audit
  `verify_provider_request` compare the payload against the participant's requested model.

## Section 4 — pipeline, provenance, report and CLI wiring

- `pipeline.run_case` records `model_routing` (version, participant models, distinct count,
  reviewer model and whether it is also a participant model, identity source/enforcement,
  identity checks and violations, and an explicit note that only participant model assignment
  differs) only when a routed client is used. Plain runs keep the historical shape:
  no `model_routing` key, `schema_version` still 2.
- `generator_models` becomes a per-participant mapping on routed runs (advocates, judges and
  the reviewer) while remaining a single label on plain runs; `generator_models_from_result`
  still returns a sorted list and no longer double-counts comma-joined role labels.
- `call_log.jsonl` and `context.json` record `requested_model`, `responding_model` and
  `model_identity` for every call; the existing `model` field now carries the requested model.
- `report.py` adds a `## Model routing` section only when `model_routing` exists, listing the
  seven assignments, the distinct count, the separate reviewer model and identity results.
- CLI `run` gains `--execution-version {single_llm,multi_llm}`, `--model-<participant>` for all
  seven participants, and `--reviewer-model`. Assignment is validated before any run directory
  is created, so a rejected assignment leaves no partial output. Omitting `--execution-version`
  keeps the legacy single-provider command unchanged; experiment/eval commands are untouched.

## Section 5 — deliberate non-goals for 07A

- No Streamlit UI selector for the two versions (later phase).
- No cross-version research comparison or aggregation of `single_llm` vs `multi_llm` results
  (later phase); stability/order/ablation remain single-judge research observations.
- No seven free-model identifiers are hardcoded, no live provider is contacted, and no
  `.env`/credential is read.
- No historical `runs/` artifact is rewritten; older artifacts simply lack `model_routing`.

## Remaining limitations

Live provider behavior, real responding-model identity across vendors, per-model credential
provisioning and billing, and human semantic review remain unverified offline. Deterministic
identity checks cannot prove that a model's output is semantically independent of another
participant's model.
