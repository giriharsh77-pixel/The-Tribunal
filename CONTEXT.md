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

Final Turn 07A offline evidence: **191 passed in 56.00s**, critical Ruff and `compileall`
passed, mock CLI smoke passed for both versions with equal prompt hashes, and
stability/order/ablation plus persona/fact evaluations passed on the routed run. No live call,
credential read, commit, push, deployment or historical `runs/` edit occurred; Streamlit
version selection, cross-version research comparison and deployment remain later phases. Record:
[development log](docs/development/turn-07.md) · [verification](docs/verification/turn-07a.md).

## Turn 06B coding model provenance · 23 December 2026

This build was performed in OpenCode using `openai/gpt-5.6-luna-fast`, switched because of
previous coding-model quota limitations. Historical model attribution is preserved.

Final Turn 06B verification: 164 tests passed in 58.79s; mock batch smoke with two shuffled
repetitions passed. No live calls, secrets, historical-run edits, commit, push or deployment
occurred.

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

## Turn 05B coding model handoff · 23 December 2026

Resume [Turn 05B](docs/development/turn-05b.md) in OpenCode. Requested coding model: GPT-6.2 Astra, pending availability. Keep Gemini as the Tribunal runtime with OpenRouter available. Use offline tests only for this build.

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md) · [Case-pack compliance](docs/case-pack-compliance.md) · [Final verification](docs/final-verification.md)

## Current state

Turn 05C: [attempt comparison](docs/development/turn-05c.md) shows that the
low-reasoning Gemini trial stopped on previously present evidence issues during
successive reviews of Daenerys. The new reviewer requests all findings across
every field at once; evidence basis and whole-field repair instructions are explicit.
The courtroom honors the configured retry limit (default two).
[Offline verification](docs/verification/turn-05c.md): 146 tests passed; live
review completeness with the new prompt has not been measured.

Turn 05B supersedes the Turn 05 verification status below for reasoning retries:
the specified December 23 Gemini trial stopped before judging on prosecution
attribution errors. Corrective retries now preserve unaffected fields when findings
identify exact paths, and reconstructed drafts undergo full review. Fresh trials
remain required. See [attempt analysis](docs/development/turn-05b.md) and
[offline verification](docs/verification/turn-05b.md). Live reliability of these
changes is unmeasured.

Build Turn 05 (2026-12-23) delivers final engineering and deployment readiness on top of the
Turn 04B six-section Streamlit UI and Turn 02/03 pipeline/audit bundle. All Turn 05 changes remain
uncommitted; no commit, push, deployment, `.env` read or live provider call occurred. Historical
`runs/` artifacts remain unchanged (137/137 SHA-256 checks OK), and `fixtures/recorded/index.json`
remains honestly empty.

- **Provider-independent configuration (`tribunal/llm.py`, `cli.py`, `scripts/run_all.sh`).**
  Provider registry supports `gemini` (default live provider), `openrouter` alternative, `openai`
  generic OpenAI-compatible endpoint (legacy `TRIBUNAL_BASE_URL`/`TRIBUNAL_API_KEY`/`TRIBUNAL_MODEL`
  preserved) and offline `mock`. Resolution precedence is explicit call/CLI override > process
  environment > Streamlit Secrets > default. Managed Gemini/OpenRouter endpoints are fixed;
  providers use only their own key/model variables (no cross-sending credentials); unknown
  providers, missing keys, conflicting managed endpoints and unsupported parameters fail with
  sanitized `configuration_error`. `LLMConfig.snapshot()` and provenance record effective
  provider/model, sanitized base URL, temperature, token limit, reasoning effort and timeout
  without API keys. CLI `--provider` choices are `gemini|openrouter|openai|mock`; `.env` is
  loaded only for non-mock CLI invocation.
- **Public demo and live safeguards (`tribunal/safeguards.py`, `ui/state.py`, `ui/*`,
  `cli.py`, `scripts/run_all.sh`).** Public default is offline mock/demo with zero provider
  calls. Live execution is disabled by default and requires server-side
  `TRIBUNAL_LIVE_ENABLED=true`, an allow-listed server-supplied `TRIBUNAL_OPERATOR_ID`
  (checked against `TRIBUNAL_ALLOWED_OPERATORS`) rechecked at execution time and explicit UI
  confirmation. Bounds include per-trial calls/retries/timeouts, process-local in-memory rate
  and concurrency limits and duplicate-run protection; live CLI calls use the same policy and
  batch live execution additionally needs `ALLOW_LIVE=1`. UI discloses effective provider/model,
  minimum 14-call notice and possible charges. Rate/concurrency limits are process-local, not a
  distributed budget; public Streamlit Cloud has no built-in user login, so live execution stays
  disabled on public deployments unless external auth and provider-side spending controls exist.
- **Evidence-attribution corrections (`tribunal/demo.py`, `facts.py`, `validate.py`).**
  `FACT_TITLES["F6"]` is corrected to "Alone, with no trial or warning" without altering
  `FACTS["F6"]`. Profile-required admissions that previously attached unrelated fact IDs
  (Tyrion Varys/raise/misjudged → F5/F4, Grey Worm grief/loyalty → F3/F8, Daenerys unarmed → F6)
  now carry `basis: role_profile_instruction`, `not_independent_evidence: true` and empty
  independent `facts: []`; genuine fact admissions keep `basis: agreed_fact`. Claim support is
  `unverified_semantic`; deterministic checks are leads, not proof.
- **Synthetic integrity (`demo.py`, `pipeline.py`, `audit.py`, `report.py`, `experiments.py`,
  `evals.py`, UI).** Prewritten curated demo (`curated_prewritten`, zero provider calls),
  simulated review (`simulated_synthetic`, `semantic_approval: false`,
  `human_verification: not_performed`), model-generated assignment review and human verification
  are explicitly distinct. Mock/synthetic experiments and evaluations record `synthetic: true`,
  `empirical_measurement: false`, `evidence_class: synthetic_deterministic_demo` and
  `human_verification: not_performed`; they are not empirical findings. Review gates remain
  active.
- **Case-pack compliance and docs (`docs/case-pack-compliance.md`, `docs/deployment.md`,
  `docs/provider-configuration.md`, `docs/evaluation-methodology.md`,
  `docs/final-verification.md`, `docs/verification/turn-05.md`, `README.md`).** Compliance matrix
  maps the 16-page rendering by asset, implementation, checks and limitations. README has 22 sections covering
  architecture, restrictions, attribution, synthetic labels, provider config, safeguards,
  deployment, recorded-trial workflow, experiments, artifacts, CI, tests, security and limits.
- **CI and configuration (`.github/workflows/ci.yml`, `requirements.txt`,
  `requirements-dev.txt`, `.env.example`, `.streamlit/secrets.toml.example`).** Offline mock-only
  push/PR CI on Ubuntu/Python 3.14 with `contents: read`, no credentials/`secrets.` references,
  critical Ruff checks, pytest/AppTest, mock CLI batch smoke and six-section AppTest navigation.
  Runtime requirements stay Streamlit Community Cloud compatible; dev tooling pins
  `pytest==9.1.1` and `ruff==0.16.9`. Examples contain placeholders only.
- **Recorded-trial workflow (`fixtures/recorded/README.md`, `tribunal/recorded.py`).**
  Read-only replay gating preserved (schema v2, completed/live/reviewed, manifest checksum and
  `manifest_sha256`, allow-listed operators, explicit exercise-leader approval and zero-call
  replay). No live fixture was fabricated or registered.

## Turn 06 — public free-only execution and UI corrections

Turn 06 adds a separate, disabled-by-default public OpenRouter free lane
([tribunal/public_free.py](../tribunal/public_free.py)) with server-side settings
`TRIBUNAL_PUBLIC_FREE_ENABLED`, `TRIBUNAL_PUBLIC_FREE_MODEL`,
`TRIBUNAL_PUBLIC_MAX_CALLS`, `TRIBUNAL_PUBLIC_MAX_RETRIES` and
`TRIBUNAL_PUBLIC_COOLDOWN_SECONDS`; it reuses `OPENROUTER_API_KEY`, enforces free-only
model/endpoint rules at configuration and request boundaries, one concurrent trial,
a shared 15-request/minute window, per-session cooldown, bounded call/retry/duration
limits, explicit confirmation and readiness rechecks. Requested vs responding model
metadata is recorded; Gemini remains the default private live provider. UI fixes:
Start new trial resets and opens the Live Courtroom, Explore evidence opens the evidence
browser, evidence citation buttons resolve the agreed fact, research experiment selection
filters charts, private run buttons reflect backend readiness, prompts are concise
(`PROMPT_VERSION = "turn-06-v1"`).

## Verification and remaining limitations

- Final offline suite: `132 passed in 45.40s` (clean env, mock/false); targeted Turn 05
  regressions `18 passed in 7.66s`; fresh copy excluding ignored `runs/`/`.env`:
  `132 passed in 36.77s`; CLI/batch smoke all exit `0`; critical Ruff passed; live-disabled guard
  exited `1` sanitized without artifacts. See [Turn 05 verification](docs/verification/turn-05.md)
  and [final verification](docs/final-verification.md).
- Live provider calls, real credentials, network/failure UX, billing/usage and deployment remain
  unverified. No empirical model-quality findings or human semantic/persona labels exist; human
  review worksheet and methodology are blank/proposed. No formal WCAG/axe/screen-reader audit.
  CI actions use major tags, not SHA pins. Deterministic redaction cannot prove arbitrary private
  text removed. No approved live fixture exists yet.
- Historical artifacts predate schema-v2 provenance/audit capture and remain labeled legacy/
  unreviewed; inventories/hashes are in [docs/artifact_inventory.md](docs/artifact_inventory.md)
  and the [runtime audit reference](docs/runtime-audit.md). Checksums prove integrity, not
  semantic truth or deterministic live generation.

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
