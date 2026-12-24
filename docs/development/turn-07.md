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

## Section 6 — Turn 07B: free-only dual-version execution (public OpenRouter lane)

Turn 07B integrates the server-side public free-only OpenRouter lane with Turn 07A's
dual-version routing. One pipeline serves both versions; only the participant model
assignment differs.

**Model provenance.** Turn 07A was implemented in OpenCode with
`opencode/mimo-v2.6-flash-free` ("MiMo-V2.6-Flash Free"). Turn 07B was initiated by MiMo-V2.6-Flash
Free and interrupted before completion; it is continued in OpenCode with
`opencode/nemotron-3-5-super-vl` ("Nemotron 3.5 Super VL (free)"). The development coding model
is independent of the Tribunal's participant and reviewer models. Earlier attribution
(GPT-6.2 Astra for Turns 05B/05C, GPT-5.6 Luna Fast for Turns 06B/06C) is preserved.

**Configuration (server-side, environment or Streamlit Secrets only; placeholders documented,
never live IDs):**
- `TRIBUNAL_PUBLIC_FREE_ENABLED` = `true`
- `OPENROUTER_API_KEY` (required; never inherited from Gemini or generic OpenAI)
- `TRIBUNAL_PUBLIC_SINGLE_MODEL` (Version 1: one fixed `vendor/model:free` for all seven)
- `TRIBUNAL_PUBLIC_MODEL_JON/TYRION/DAENERYS/GREY_WORM/KANT/MILL/ARENDT` (Version 2: seven
  distinct fixed `vendor/model:free` identifiers)
- `TRIBUNAL_PUBLIC_REVIEWER_MODEL` (explicit, fixed, identical across versions; may reuse a
  participant model, never an eighth participant)
- `TRIBUNAL_PUBLIC_MAX_CALLS`, `TRIBUNAL_PUBLIC_MAX_RETRIES`,
  `TRIBUNAL_PUBLIC_COOLDOWN_SECONDS`

Rejected: `openrouter/free`, auto routers (`auto`, `default`, `latest`, `*` and similar),
wildcards, paid model identifiers, arbitrary `TRIBUNAL_BASE_URL`, browser-supplied model
overrides and malformed identifiers. An incomplete Version 2 never disables a correct Version 1,
and vice versa. No model availability is invented.

**Shared quota protection.** One `PublicTrial` lease serves all seven participant clients and
the reviewer client: one call budget, one deadline, one 15-requests-per-60-seconds window, one
cooldown, one provider backoff and one concurrency guard. `quota.reserve` is atomic; leases are
released on success, failure, timeout, validation rejection and exception. Quota is never
multiplied by seven or eight.

**Model identity.** Per-call requested-vs-responding identity is canonicalized (case,
separator and `:free`/`:nitro` variants collapse; documented aliases are applied). Aggregate
status is `VERIFIED`, `UNVERIFIED`, `FAILED` or `NOT_APPLICABLE`; a missing responding model
never verifies, an unexpected responding model fails closed under strict enforcement, and
mock/curated clients report `NOT_APPLICABLE`. Reviewer identity is tracked separately.

**Readiness.** `readiness(version=...)` and `version_readiness(...)` make zero network calls and
report sanitized reasons per version independently (`Configuration required`, `Confirmation
required`, `Trial already running`, `Cooldown active`, `Quota exhausted`, `Temporarily
unavailable`, `Ready`). They never claim provider availability without evidence and expose a
clean backend interface for the Turn 07C Streamlit version selector.

**Audit/provenance.** Context, call log, metrics, manifest and report capture execution
version, assignment, reviewer model, requested/responding identities, aggregate identity status,
distinct requested/verified participant counts, shared-quota consumption, retry/failure counts,
elapsed time, provider-reported token usage (never estimated), prompt version/hashes and
validation/review outcomes. Failed runs preserve partial audit evidence without
`results.json`/`report.md`; no completed artifacts are published for incomplete trials.

**Deliberate non-goals for 07B.** No Streamlit UI selector for the two versions (Turn 07C), no
cross-version research comparison or merged verdict, no seven live free-model IDs hardcoded, no
live provider contacted, no `.env`/credential read, no historical `runs/` artifact rewritten.

**Verification.** `239 passed in 60.46s` (191 baseline + 48 Turn 07B regressions); mock CLI
smoke passed for both versions with separate verdicts; stability/order/ablation and
persona/fact smoke tests passed; Streamlit AppTests passed; `git diff --check` clean; no
credentials introduced; `runs/` unchanged.

### Turn 07C continuation

Nemotron 3.5 Super VL (free) initiated Turn 07C. GPT-5.6 Luna continued the existing implementation in OpenCode. The Streamlit UI preserves Version 1 and Version 2 results independently in one session, including audit bundles, while version selection itself performs no calls. Test isolation was corrected at the imported `tribunal.ui.dossier.server_secrets` lookup. Offline verification recorded 21 targeted tests and 260 tests in each of two complete suite runs. Browser/live-provider verification was not performed.

### Turn 07D — controlled comparison

GPT-5.6 Luna (`openai/gpt-5.6-luna`) continued the Tribunal implementation in OpenCode.
A pure comparison module now derives comparability, verdict changes, evidence frequencies,
model assignments, execution and audit metrics without fabricating unavailable values.
Research Lab exposes a session-scoped Version Comparison view and sanitized JSON/CSV/Markdown
exports. Synthetic and live records are separated, judicial verdicts are never merged, and
interpretation remains descriptive. Focused tests passed 3, combined Turn 07C/07D tests
passed 24, and the full offline suite passed 263. No live/browser verification was performed.

### Turn 07E — comparison contract correction

GPT-5.6 Luna (`openai/gpt-5.6-luna`) inspected genuine routed mock outputs rather than
relying only on handcrafted fixtures. The comparison engine was corrected to consume
canonical routing fields and audit metric counts, validate exact seven-role V1/V2 mappings,
and distinguish unavailable data from zero. Focused tests passed 4, combined 07C/07D/07E
tests passed 25, and the complete offline suite passed 264.

### Turn 08A — provider failure diagnostics

GPT-5.6 Luna (`openai/gpt-5.6-luna`) continued the project with a focused reliability turn.
The deployed failure remains a sanitized provider-unavailable observation, not a known root
cause. Failure categories and safe diagnostics were strengthened, public-free generation and
time limits became administrator-configurable within bounds, and an operator-only one-request
diagnostic CLI was added. No live diagnostic was executed.
