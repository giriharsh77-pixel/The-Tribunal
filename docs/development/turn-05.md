# Build Turn 05 — Final engineering and deployment readiness

[Verification](../verification/turn-05.md) · [Final verification](../final-verification.md) ·
[Case-pack compliance](../case-pack-compliance.md) · [Requirements traceability](../requirements-traceability.md) ·
[Audit trail](../../AUDIT_TRAIL.md)

Date: 2026-12-23. Base: commit `0bd99df` (Turn 04B committed state); all Turn 05 changes are
uncommitted. No commit, push, deployment, live provider call or `.env` read was performed.
Historical `runs/` files were hash-checked against the pre-edit baseline and left unchanged.

## Objective and constraints

Prepare the TRB-JS-001 tribunal for public deployment through Streamlit Community Cloud while
preserving the seven-agent independence protocol, structural/assignment review gates,
schema-v2 provenance, separate judge verdicts (never merged/majority/winner), historical
`runs/` evidence, all existing tests and honest limitations.

## Review findings and decisions

1. **Provider coupling and missing live policy.** Live usage relied on a single legacy
   OpenAI-compatible configuration and had no server-side default-disable/allow-list policy,
   process-local rate/concurrency limits, request timeout or effective provider in provenance.
   Decision: add a provider registry (`gemini` default live, `openrouter` alternative, generic
   `openai`, offline `mock`), resolve configuration with explicit > environment > Secrets >
   default precedence, keep managed endpoints fixed, reject unsupported parameters and cross-
   provider credential leakage, and persist effective provider metadata without keys.
2. **Public demo safety.** The app must open and run offline with no credentials and refuse live
   execution unless `TRIBUNAL_LIVE_ENABLED` is explicitly true, the server-supplied operator id
   is allow-listed and the user explicitly confirms. Decision: enforce these at execution time
   in `ui/state.py` before creating any client; keep the default UI provider mock and require
   operator-side setup for live mode. CLI live commands use the same policy and batch script
   still requires explicit provider plus `ALLOW_LIVE=1`. Rate/concurrency limits are documented
   as process-local in-memory controls, not a distributed spending ledger.
3. **Evidence attribution defects in curated demo.** Audit found profile-required admissions
   were being attached to charge-sheet fact IDs (Tyrion Varys/raise/misjudged, Grey Worm
   grief/loyalty, Daenerys unarmed) and `FACT_TITLES["F6"]` inaccurately used "unarmed". Decision:
   add structured admission `basis`/`evidence_class`/`not_independent_evidence`; keep profile
   instructions with empty independent facts; correct F6 title to "Alone, with no trial or
   warning" without changing `FACTS`; mark all claim support `unverified_semantic`; add targeted
   attribution regressions.
4. **Synthetic review looked like semantic approval.** Curated/mock client review passed a
   structural gate with empty findings and could be misread as semantic approval. Decision:
   distinguish `simulated_synthetic` review, model-generated assignment review and human
   verification in pipeline results, every attempt, manifests, reports, UI/R&D and experiments/
   evaluations. Simulated review records `semantic_approval: false` and
   `human_verification: not_performed`; mock experiments/evals record `synthetic: true`,
   `empirical_measurement: false` and `evidence_class: synthetic_deterministic_demo`.
5. **Compliance matrix lacked full pagination review.** On-disk `.docx` XML has 11 explicit page
   breaks (12 formatted pages), not 16 despite the brief's description. Decision: map every
   actual page 1–12 and reserve page 13–16 as explicitly labeled cross-check checklist slots so
   no missing source pages are invented, while satisfying full traceability and honest status.
6. **No automated offline CI or deployment guidance.** Decision: add `.github/workflows/ci.yml`
   for push/PR with Ubuntu, Python 3.14, pinned dev/runtime deps, least-privilege
   `contents: read`, critical Ruff checks, offline pytest/AppTest, mock CLI batch smoke and six-
   section AppTest navigation smoke; no provider credentials or `secrets.` references. Add
   `requirements-dev.txt`, placeholder-only `.env.example` and
   `.streamlit/secrets.toml.example`, and deployment/provider/evaluation/final-verification
   docs. Runtime `requirements.txt` remains Streamlit Cloud compatible.

## Implementation details

### Provider architecture and configuration (`tribunal/llm.py`, `tribunal/cli.py`, `scripts/run_all.sh`)

- Added `DEFAULT_LIVE_PROVIDER = "gemini"` and `PROVIDER_REGISTRY` entries with endpoint,
  key/model variable names, required-key flag and supported parameters. Normalized aliases and
  unknown-provider rejection. `resolve_provider_name` and `config_lookup` implement explicit >
  environment > Secrets > default; legacy `TRIBUNAL_BASE_URL`/`TRIBUNAL_API_KEY`/`TRIBUNAL_MODEL`
  only select/use the generic provider when no Gemini configuration exists.
- Managed Gemini/OpenRouter endpoints reject conflicting custom `base_url`. Unsupported
  `reasoning_effort` on OpenRouter and unknown override names fail with sanitized
  `configuration_error`. `LLMConfig.snapshot()` records effective provider, safe base URL,
  model, temperature, max tokens, reasoning effort and timeout without API key.
- Redaction covers `sk-` and Google `AIza` key forms plus headers/credential assignments.
- CLI `--provider` supports `gemini|openrouter|openai|mock`, defaulting to registry resolution;
  `.env` loads only for non-mock CLI usage; live CLI calls assert server-side policy. Batch
  script accepts all four providers, still exits 2 before Python for missing provider or live
  without `ALLOW_LIVE=1`.

### Safeguards and execution state (`tribunal/safeguards.py`, `tribunal/ui/state.py`, UI files)

- Added execution-time policy exceptions/checks (`LiveExecutionDisabled`,
  `LiveExecutionNotAuthorized`, `LiveExecutionNotConfirmed`), `LiveRateLimiter`,
  `ConcurrencyLimiter`, process-local registry getters and `ExecutionLimits.from_env()` with
  bounds: max calls 60 (cap 500), retries 2 (cap 5), max trial seconds 900 (cap 7200), rate
  3/min (cap 60), concurrency 1 (cap 8), timeout 180s (cap 600).
- `execute_trial` validates server Secrets, rechecks live enablement/allow-list/operator and
  confirmation before client creation, applies rate/concurrency gates, prevents duplicate
  in-progress runs, passes limits/timeout, captures sanitized artifacts and partial failures,
  and never falls back to mock on a failed live run.
- UI discloses effective server-selected provider/model, minimum 14-call warning and possible
  provider charges; states explicit synthetic/simulated-review/not-semantic-approval/human-
  verification labels and honest empty recorded-replay state.

### Synthetic integrity and evidence attribution (`tribunal/demo.py`, `tribunal/validate.py`, `tribunal/pipeline.py`, `tribunal/audit.py`, `tribunal/report.py`, `tribunal/experiments.py`, `tribunal/evals.py`, UI)

- `DEMO_METADATA` and `CuratedDemoClient` carry `review_kind`, `semantic_approval: false`,
  `human_verified: false`, `human_verification: not_performed`, `support_status:
  unverified_semantic` and evidence-class documentation. Profile admissions have
  `basis: role_profile_instruction`, `facts: []`, `not_independent_evidence: true`; genuine
  fact admissions keep `basis: agreed_fact`.
- Pipeline persists `review_provenance` (`type`, `simulated`, `semantic_approval`,
  `human_verification`) in results/manifests and per-attempt review data; report and UI surfaces
  label simulated/synthetic review and human verification not performed.
- Experiments/evaluations label synthetic mock artifacts non-empirical and preserve raw invalid
  observations while excluding them from valid metrics. Reports include evidence class,
  empirical measurement false and human verification status.

### Documentation and CI (`.github/workflows/ci.yml`, `README.md`, `docs/*`, `fixtures/recorded/README.md`, `AUDIT_TRAIL.md`, `CONTEXT.md`)

- Rewrote README with 22 sections covering architecture, evidence restrictions, attribution
  corrections, synthetic integrity, provider config/switching, safeguards, Streamlit deployment,
  recorded-trial workflow, experiments/evals, CLI/artifacts, CI, tests, security, docs map,
  limitations, Turn 05 status and provenance; no invented URLs/badges.
- Added `docs/deployment.md`, `docs/provider-configuration.md`,
  `docs/evaluation-methodology.md`, `docs/final-verification.md`,
  `docs/verification/turn-05.md`; updated compliance matrix, traceability, fixture approval
  workflow with sanitization/manifest hash/zero-call replay checks, requirements traceability
  rows TRB-25–TRB-32, and updated project context.
- Added placeholder-only `.env.example` and `.streamlit/secrets.toml.example` plus
  `requirements-dev.txt` (pytest 9.1.1, ruff 0.16.9). No real credentials or `sk-`/`AIza`
  sequences in tracked examples.

## Files created or modified

Created: `.github/workflows/ci.yml`, `.streamlit/secrets.toml.example`,
`requirements-dev.txt`, `docs/deployment.md`, `docs/provider-configuration.md`,
`docs/evaluation-methodology.md`, `docs/final-verification.md`,
`docs/verification/turn-05.md`, `tests/test_turn05_readiness.py`.

Modified: `.env.example`, `scripts/run_all.sh`, `tribunal/audit.py`, `tribunal/cli.py`,
`tribunal/demo.py`, `tribunal/evals.py`, `tribunal/experiments.py`, `tribunal/facts.py`,
`tribunal/llm.py`, `tribunal/pipeline.py`, `tribunal/prompts.py`, `tribunal/report.py`,
`tribunal/safeguards.py`, `tribunal/ui/audit_inspector.py`, `tribunal/ui/chamber.py`,
`tribunal/ui/courtroom.py`, `tribunal/ui/research.py`, `tribunal/ui/sidebar.py`,
`tribunal/ui/state.py`, `tribunal/validate.py`, `README.md`, `CONTEXT.md`,
`AUDIT_TRAIL.md`, `docs/case-pack-compliance.md`,
`docs/requirements-traceability.md`, `docs/development/turn-05.md`,
`fixtures/recorded/README.md`.

Historical `runs/` artifacts and `fixtures/recorded/index.json` were not modified. No existing
test assertion was weakened; new coverage lives in `tests/test_turn05_readiness.py`.

## Outcomes and limitations

- **Failing-first:** `tests/test_turn05_readiness.py` initially `18 failed in 7.08s`; first
  implementation pass `7 failed, 11 passed in 4.02s`; pre-final-docs full suite `130 passed,
  2 failed in 41.12s` (missing docs only); final targeted `18 passed in 7.66s`; final full
  offline suite `132 passed in 45.40s` (clean env, mock/false). Fresh-copy suite excluding
  ignored `runs/` and `.env`: `132 passed in 36.77s`.
- **Smoke and integrity:** all seven offline mock CLI/batch/experiment/evaluation commands
  exited `0` in a fresh temporary directory; smoke runs preserved separate verdicts and recorded
  `curated_prewritten`, zero calls and synthetic/non-empirical flags. Critical Ruff check passed;
  live-disabled CLI guard exited `1` with sanitized text before any client/artifact; historical
  `runs/` 137/137 hashes OK. Exact commands and outputs: [Turn 05 verification](../verification/turn-05.md)
  and [final verification](../final-verification.md).
- **Limitations:** no live call or deployment; no human semantic labels; process-local
  rate/concurrency limits; no built-in public authentication; empty approved-fixture registry;
  12-page source document vs 16 checklist slots; formal accessibility audit not performed.
