# Tribunal project context

## Turn 07A status · 24 December 2026

Coding provenance: OpenCode `opencode/mimo-v2.6-flash-free` ("MiMo-V2.6-Flash Free"), replacing
`openai/gpt-5.6-luna-fast` because of previous coding-model quota limitations; Turn 05B/05C
(GPT-6.2 Astra) and 06B/06C (GPT-5.6 Luna Fast) attribution is preserved.

Turn 07A adds dual-version execution behind one pipeline: `single_llm` gives all seven
participants one explicitly selected model, `multi_llm` gives each a different one. The shared
contract in `tribunal/routing.py` rejects duplicate/missing/unknown/malformed identifiers and
automatic routing selectors such as `openrouter/free`, keeps mock/live providers unmixed and
configures the reviewer separately; `RoutedClient` selects the participant from the out-of-band
route, so no routing metadata reaches model-visible prompts. Requested/responding models are
recorded per call, unexpected responding models are refused, participant clients are built
eagerly with no silent substitution, and only routed runs gain a `model_routing` block. The
Turn 06C admission blocker is closed: each published admission ID carries its concession
(`profiles.ADMISSION_CONCESSIONS`, `PROMPT_VERSION = "turn-07a-v1"`).

Final Turn 07A offline evidence: **191 passed in 56.00s**; critical Ruff, `compileall`, mock CLI
smoke, experiments and evaluations passed for both versions. No live call, credential read,
commit, push, deployment or historical `runs/` edit occurred; later phases include Streamlit
version selection, cross-version research comparison and deployment. Record:
[development log](docs/development/turn-07.md) · [verification](docs/verification/turn-07a.md).

## Turn 07B status · 24 December 2026

Coding provenance: OpenCode, `opencode/nemotron-3-5-super-vl` ("Nemotron 3.5 Super VL (free)"),
continuing Turn 07B after it was initiated by `opencode/mimo-v2.6-flash-free`
("MiMo-V2.6-Flash Free") and interrupted before completion. MiMo-V2.6-Flash Free implemented
the server-side public free lane (`tribunal/public_free.py`), canonical model-identity
normalization and aggregate identity status in `tribunal/routing.py`, and the audit/provenance
integration in `tribunal/audit.py`, `tribunal/pipeline.py`, `tribunal/provenance.py` and
`tribunal/report.py`. Nemotron 3.5 Super VL (free) inspected and preserved that work, completed
the version-aware free-only configuration (`TRIBUNAL_PUBLIC_SINGLE_MODEL`,
`TRIBUNAL_PUBLIC_MODEL_JON/TYRION/DAENERYS/GREY_WORM/KANT/MILL/ARENDT`,
`TRIBUNAL_PUBLIC_REVIEWER_MODEL`), wired role-routed public clients through the shared trial
lease, and corrected three regression tests. Earlier attribution (GPT-6.2 Astra for Turns 05B/05C,
GPT-5.6 Luna Fast for Turns 06B/06C, MiMo-V2.6-Flash Free for Turn 07A) is preserved. The
development coding model is independent of the Tribunal's participant and reviewer models.

Turn 07B integrates the public free-only OpenRouter lane with Turn 07A's dual-version routing:
Version 1 (`single_llm`) plays all seven participants with one explicitly configured fixed
`vendor/model:free` identifier; Version 2 (`multi_llm`) plays each with a different one. One
shared trial lease, call budget, deadline, request window (15/60s), cooldown, provider backoff
and concurrency guard serve all seven participants plus the reviewer; quota is never multiplied.
Model identity (requested vs responding, canonicalized, per-call and aggregate
`VERIFIED`/`UNVERIFIED`/`FAILED`/`NOT_APPLICABLE`) is captured in context, call log, metrics,
manifest and report. Version-aware zero-network readiness reports sanitized reasons for both
versions independently. No live provider call, credential read, commit, push, deployment or
historical `runs/` edit occurred.

Final Turn 07B offline evidence: **239 passed** (191 baseline + 48 Turn 07B regressions),
critical Ruff introduces no new error categories, `git diff --check` clean, mock CLI smoke
passed for both versions with separate verdicts, stability/order/ablation and persona/fact
evaluations passed, Streamlit AppTests passed, and `runs/` artifacts are unchanged. Record:
[development log](docs/development/turn-07.md) · [verification](docs/verification/turn-07b.md).

## Turn 06B/06C provenance

Turn 06B used `openai/gpt-5.6-luna-fast` because of coding-model quota limitations; historical
attribution is preserved. Turn 06B/06C offline verification passed with mock smoke and strict
admission-ID regressions; no live calls, secrets, historical-run edits, commit or deployment.

## Turn 06C status

Turn 06C adds the shared strict admission-ID contract and three dedicated regressions. Final
offline verification is recorded in [docs/verification/turn-06c.md](docs/verification/turn-06c.md):
167 tests passed, Ruff critical checks passed, and mock experiments/evaluations completed with
synthetic/non-empirical labels. No live provider access or historical-run modification occurred.

## Final academic submission status

Feature development is frozen. `README.md` and `SUBMISSION.md` now provide professor-facing
project, architecture, reproduction, verification and limitation information. The final
offline evidence remains 167 passing tests; this does not claim live execution, human semantic
verification, complete empirical validation or an approved recorded fixture. The application
and repository URLs supplied for submission are links only and were not accessed or modified
during this documentation pass.

Unresolved requirements are external: authorized live-provider verification, independent human
semantic/persona labels and calibration, formal accessibility audit, approved recorded replay,
and final release hash comparison. No application logic was changed.

Scope note: the freeze above describes the Turn 06C documentation pass; Turn 07A later reopens
a bounded, separately specified phase whose current offline evidence is 191 passing tests
([turn-07a verification](docs/verification/turn-07a.md)). The external requirements above are unchanged.

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md) · [Case-pack compliance](docs/case-pack-compliance.md) · [Final verification](docs/final-verification.md) · [File inventory](docs/artifact_inventory.md)

## Case inputs and immutable source boundaries

The [case asset pack](The%20Tribunal_%20the%20Jon%20Snow%20case%20asset%20pack.docx) is the
course source (Assets 01–08, F1–F8, six open questions, four advocate profiles, three judge
profiles with nine books and five questions each). Runtime prompts use transcriptions in
`tribunal/facts.py`, `tribunal/profiles.py` and `tribunal/prompts.py`; editing the Word file
alone does not change prompts. Decision-time evidence rules take precedence over background and
later events; prohibited sources remain disabled unless the exercise leader clearly authorizes
them (the leader-exception sentence is retained). Seven independent agents run with assignment-
aware review gates; three judge verdicts stay separate and are never merged.

## Next tasks
1. Obtain independent human semantic labels for claim support/persona fidelity and calibrate
   reviewers; do not fabricate labels or report mock metrics as empirical.
2. Authorize a carefully bounded live trial under deployment/provider safeguards; record real
   provider/model identity, usage/cost and failure behavior without leaking secrets.
3. Sanitize, review and obtain exercise-leader approval for a genuinely completed live run, then
   register it with `manifest_sha256` for zero-call replay (or keep the honest empty state).
4. Remaining proposed work: manual per-draft approve/reject editing, distributed rate/cost
   accounting, built-in public authentication, formal accessibility audit, committed
   baseline/model-revision pinning and CI action SHA pinning.

## Turn 07C final verification

The dual-version Streamlit UI preserves independent same-session results and audit bundles. Nemotron 3.5 Super VL (free) initiated Turn 07C; GPT-5.6 Luna continued it in OpenCode. The targeted UI module passed 21 tests and the full offline suite passed 260 tests twice. Browser/live execution was not verified.

## Turn 07D status

Turn 07D adds deterministic cross-version comparison helpers and a Research Lab view.
Comparison records remain session-scoped, synthetic/live modes are not combined, and
missing provenance, tokens, costs, and identity verification remain explicitly unavailable.
The comparison does not merge judicial verdicts or claim statistical significance.

## Turn 07E contract correction

Genuine routed mock artifacts confirmed the pipeline contract. Comparison now uses the
canonical routing identity/count/order fields and audit metrics, rejects malformed or
failed mappings, and preserves missing values as unavailable. Offline verification passed
264 tests; no live or browser verification was performed.

## Turn 08A status

Turn 08A added safe provider diagnostic categories, response metadata, configurable public
free token/request/trial limits, and an operator-only single-request `diagnose` CLI. The
reported deployed failure remains categorized as provider availability until a diagnostic
response establishes a more specific cause.

## Turn 08A diagnostic correction

The diagnostic CLI now handles command-specific arguments correctly, routes through the
existing public-free boundary with an explicit Jon Snow advocate route, validates returned
JSON and advocate schema, and reports safe failure metadata. New diagnostics tests pass.

## Turn 08B status

Public diagnostics now support bounded JSON mode and optional reasoning enable/disable
settings, preserve safe parser/finish/usage metadata, and enforce the full-profile strict
advocate schema. Defaults remain unchanged when settings are unset.

## Turn 08C status

Structured JSON mode and reasoning settings now resolve only through the `TRIBUNAL_PUBLIC_`
prefix, and serialized payload tests verify the actual OpenRouter request. Advocate prompts
now state complete cardinality and field contracts; strict Jon validation remains mandatory.
The three live diagnostic outcomes remain accurately classified without fabricated content.

## Turn 08D status

Admission prompts now distinguish profile-only instructions from evidence-backed admissions,
with explicit citation requirements and no invented substantive examples. Validator feedback
identifies admission IDs, paths, basis, and required correction while remaining strict.

## Turn 08E status
Reviewer output now distinguishes actionable violations from successful observations.
Structured findings require category, path, claim, evidence, explanation, and correction.
Explicit non-violations are removed before review decisions; malformed reviewer output
remains fail-closed. Historical string artifacts remain readable.
## Turn 08F status
Reviewer normalization no longer uses unrestricted compliance substrings. Repair planning
keeps valid paths despite malformed siblings, rejects broad/protected paths, deduplicates,
and prefers narrower paths. Ambiguous and unresolved review findings remain fail-closed.
## Turns 09A–09C
- 09A added official and uploaded charge-sheet submission, preview, reset and SHA-256 metadata.
- 09B checks the canonical hash before execution and clears submissions on upload removal.
- 09B.4 validates ZIP checksums, identities and status offline. See tests/test_turn09b4_persistence.py. Browser restoration remains incomplete.
- 09C routes public runs by selected version and records submission metadata in context. Keep private live disabled because the legacy button lacks V2 routing.
## Turns 10A–10D status
Public free academic execution uses standard review policy by default: four advocates and three judges, seven first-attempt generations and no auxiliary reviewer calls. Enhanced semantic review remains available for advanced/nonstandard paths; deterministic validation and completion gates remain strict.
Standard academic completed runs distinguish structural validation from semantic review: reviewed is false and semantic review is not performed. Enhanced runs retain semantic review status. Review policy is persisted in runtime context, manifest and results.
## Turns 10D.3–10F status
Standard retries retain prior drafts and validation errors; courtroom disclosures distinguish
seven-call standard from fourteen-call enhanced execution. Full judge handling uses stable
judge-specific IDs with canonical reconstruction and exact legacy compatibility. Recovery used
OpenCode `openai/gpt-5.6-luna`; offline ID-only coverage includes Kant, Mill and Arendt. The
genuine Kant failure remains unreplayed.
Turn 10F adds per-model reasoning omission (Flint default); original Version 2 HTTP 400/429
observations remain diagnostic evidence only, with no live replay.
Turn 10G records genuine Flint length exhaustion and Gemma 429 evidence; offline recovery adds one
bounded 429 retry and validated model token ceilings.
Turn 10H adds a disabled-by-default Kant-only paid hybrid opt-in with bounded input/output,
two-call and conservative process-wide budget reservations; durable global accounting remains
unavailable and no live paid request was made.
Turn 10I extends the same opt-in to the immutable paid judge mapping for Kant, Mill and Arendt;
no live judicial rerun was performed.
Turn 10J records partial live success (four advocates, Kant and Arendt; Mill structurally
failed) and adds strict per-reason/per-question citation arrays plus retry-aware isolation.
Turn 10K corrects newly generated standard-academic provenance to semantic review not performed;
the user-supplied successful Version 2 execution used turn-10e-v1 and had contradictory legacy
review metadata, which is preserved as evidence rather than rewritten.
