# Tribunal — Jon Snow case (TRB-JS-001)

A reproducible, offline-verifiable multi-agent tribunal for the official TRB-JS-001 asset pack.
Four advocates argue independently for the defense and prosecution; three judges then rule
independently under distinct philosophical lenses. Verdicts are displayed **side by side and
never merged** into a majority, winner or single official answer.

The runtime uses the Python standard library. The optional Streamlit interface adds only the
pinned dependencies in `requirements.txt` (`streamlit==1.64.0`, `plotly==6.5.0`). The entire
public demonstration and test suite run offline with zero provider calls.

Offline CI workflow: [`.github/workflows/ci.yml`](.github/workflows/ci.yml) · Current status:
[Turn 05 verification](docs/verification/turn-05.md) · Requirements:
[case-pack compliance](docs/case-pack-compliance.md)

## Overview

TRB-JS-001 asks whether Jon Snow was justified in killing Daenerys Targaryen on purpose, judged
only by what Jon knew at that moment and by what he could sensibly expect to happen next. The
tribunal is a course exercise in structured moral and political judgment, not a live legal
proceeding. Modern criminal law, novels, interviews, fan theories and post-decision events are
excluded at the decision point unless the exercise leader clearly authorizes them.

The default public state is the **curated synthetic offline demonstration**: fixed prewritten
text grounded in the official case pack, with zero model calls and explicitly unavailable
token/cost figures. A live provider is optional and disabled by default. The read-only
recorded-trial replay registry ships empty and honestly reports that no approved live fixture
is available.

## Key features

- **Seven independent agents** — four advocates and three judges, each with a separate prompt,
  role profile and context boundary.
- **Provider-independent live configuration** — Google Gemini is the default live provider;
  OpenRouter is a credential-isolated alternative; a generic OpenAI-compatible endpoint remains
  available for controlled deployments.
- **Fail-closed validation and review** — every structurally valid draft receives an
  assignment-aware review before it is used or published; exhausted validation or a failed
  review withholds the completed report.
- **Bounded, auditable execution** — per-trial model-call caps, bounded retries, timeouts,
  process-local rate/concurrency limits, duplicate-execution protection and sanitized partial
  failure persistence.
- **Public safeguards disabled by default** — live execution requires server-side enablement,
  an allow-listed trusted operator identity and explicit confirmation; no UI control can bypass
  these server checks.
- **Honest evidence and synthetic labels** — agreed facts, role-profile admissions, inferences,
  predictions, counterfactuals and human-verification status are distinguished explicitly.
- **Six-section Streamlit interface** — Case Dossier, Live Courtroom, Arguments, Judicial
  Chamber, Research Lab and Audit Inspector.
- **Offline reproducibility** — pinned requirements, a mock-only CI workflow, schema-v2
  provenance, manifest checksums, safe audit ZIP export and historical artifact preservation.

## Architecture and data flow

```text
official charge sheet + role profiles
        |
        +--> Jon Snow (defense) ──┐
        +--> Tyrion Lannister ────┤  four parallel advocate calls
        +--> Daenerys Targaryen ──┤  structured validation + assignment review
        +--> Grey Worm ───────────┘  (never see another advocate's draft)
        |
        +--> Judge A (Kant-inspired)  ──┐
        +--> Judge B (Mill-inspired)  ──┤  three parallel judge calls
        +--> Judge C (Arendt-inspired) ─┘  each sees all four arguments in recorded order
                                          structured validation + assignment review
                                          (never sees another judge's ruling)
        |
        +--> results.json + report.md + manifest/metrics/context/call log/evidence trace
             three separate verdicts; no merged or majority verdict
```

A first-pass success uses 14 calls per case (seven drafts and seven assignment reviews); retries
add calls. Judges see the same charge sheet and all four arguments in a recorded order, never
another judge's ruling. Model-visible prompts contain no routing metadata such as `[ROLE:...]`;
mock routing is out-of-band.

## Case record and evidence restrictions

Case inputs are Python transcriptions in `tribunal/facts.py` and `tribunal/profiles.py`; editing
the Word asset pack alone does not change runtime prompts. Chronological decision-time evidence
restrictions take precedence over character background and later events.

- **Agreed facts** are F1–F8 from ASSET 01. Original fact text is preserved verbatim; descriptive
  UI titles (`FACT_TITLES`) are presentation labels only.
- **Six open questions** guide argument and judgment: Urgency, Necessity, Authority, Motive,
  Proportion and Responsibility.
- **Prohibited sources** remain disabled unless the exercise leader explicitly authorizes them:
  novel-only events, interviews, fan theories and modern criminal law. The asset pack's
  leader-exception sentence is retained in `tribunal/facts.py`.
- **Uncertainty labels**: predictions, guesses, assumptions, counterfactual alternatives and
  unverified motivations must be labeled where they appear. Hindsight and later outcomes never
  justify the decision.
- **Validation boundary**: deterministic checks detect malformed structure, bad fact IDs, wrong
  types, closing length, Arendt slogan use and marker-based evidence leads. They do **not** prove
  that a cited fact semantically supports a claim; that remains a human/reviewer judgment.

## Evidence attribution corrections

Turn 05 audited curated claims and admissions against the official pack and corrected mappings
that attached unrelated fact IDs merely to keep citations non-empty:

| Curated item | Correction |
|---|---|
| Tyrion "betrayed Varys" | Marked as a role-profile admission/instruction, not F5 evidence. |
| Tyrion "helped raise Daenerys" | Marked as a role-profile admission/instruction, not F5 evidence. |
| Tyrion "repeatedly misjudged her" | Marked as a role-profile admission/instruction, not a forced F4/F5 citation. |
| Grey Worm grief/loyalty bias | Marked as a role-profile admission/instruction, not F3/F8 evidence. |
| Daenerys "unarmed" claim | Marked as a role-profile admission/instruction, not F6 evidence. |
| F6 descriptive title | Corrected to "Alone, with no trial or warning" without changing `FACTS["F6"]` text. |

Structured admissions now record a `basis` (`agreed_fact` or `role_profile_instruction`), an
`evidence_class`, and `support_status: unverified_semantic`. Profile instructions are explicitly
marked `not_independent_evidence: true` and keep `facts: []`; they are mandatory instructions to
the advocate, not independent evidence. Required charge-sheet citations on substantive advocate
points and judicial reasons remain intact. Citation support is **unverified semantic support**
until independent human review, not proof.

## Synthetic integrity and human verification

The runtime keeps four things explicitly separate:

1. **Synthetic/prewritten content** — the curated offline demonstration (`tribunal/demo.py`) is
   fixed text, not live model generation. Metadata records `kind: curated_prewritten`,
   `provider_calls: 0`, `live_calls: false`, zero-cost/token unavailability and
   `support_status: unverified_semantic`.
2. **Simulated review** — curated/mock review responses set `simulated: true`,
   `review_type: simulated_synthetic`, `semantic_approval: false` and
   `human_verification: not_performed`. A structural `reviewed: true` gate result never implies
   semantic approval.
3. **Model-generated review** — a live provider review is `model_assignment_review`; it is still
   not human verification and can miss violations.
4. **Human verification** — not performed in this repository's default artifacts. Research and
   audit displays state `human_verification: not_performed`; no human labels are fabricated.

Deterministic mock experiments and evaluations are labeled `synthetic: true`,
`empirical_measurement: false`, `evidence_class: synthetic_deterministic_demo` and
`human_verification: not_performed`. They demonstrate plumbing and presentation; they must not
be reported as empirical model measurements, model quality or semantic ground truth.

## Quick start — offline demonstration

Run from the project root. The offline mock provider needs no credentials, reads no `.env` and
makes no network calls.

```sh
# Full offline test suite (no provider calls)
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider

# Single offline synthetic case
TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --out "$TMP/runs"

# Interactive six-section UI (no credentials required)
python -m streamlit run streamlit_app.py
```

In the UI, opening or navigating sections makes **zero model calls**. Click **Run offline
synthetic demonstration** to execute the curated prewritten demo; its text, structural status
and simulated-review limitation are displayed explicitly.

## Provider configuration and switching

Provider configuration is independent of client source code. The provider registry and resolver
live in `tribunal/llm.py`; endpoint and credential rules are documented in
[provider configuration](docs/provider-configuration.md).

| Provider | Live base endpoint | Key variable | Model variable | Notes |
|---|---|---|---|---|
| `gemini` (default live) | Google Gemini OpenAI-compatible endpoint | `GEMINI_API_KEY` | `GEMINI_MODEL` | Managed endpoint; default live provider when enabled. |
| `openrouter` | OpenRouter API | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL` | Alternative; uses only its own credentials. |
| `openai` (generic) | `TRIBUNAL_BASE_URL` | `TRIBUNAL_API_KEY` | `TRIBUNAL_MODEL` | Generic OpenAI-compatible endpoint; legacy variables preserved. |
| `mock` | none | none | `curated-synthetic-demo-v1` | Offline synthetic demonstration; default public mode. |

**Precedence:** explicit CLI/function override > process environment > Streamlit Secrets >
default. The CLI preserves `.env` loading for live invocation only when `--provider` and
`TRIBUNAL_PROVIDER` are not `mock`; Streamlit uses server-side Secrets. Never commit `.env`,
`.streamlit/secrets.toml`, API keys or authorization headers.

Switching provider requires configuration only, not source changes. Each provider reads only
its own key/model variables; credentials are never cross-sent. Managed provider endpoints are
fixed so environment values cannot redirect their credentials to another host. Unsupported
parameters (for example `reasoning_effort` on OpenRouter) fail explicitly with a sanitized
configuration error. See [docs/provider-configuration.md](docs/provider-configuration.md) for the
complete variable table, alias list, precedence examples and live-switching rules.

## Public free-only execution (optional)

Turn 06 adds a separate, disabled-by-default public OpenRouter free lane. It is configured
server-side only and never changes the default Gemini private live provider.

Keys (environment or Streamlit Secrets): `TRIBUNAL_PUBLIC_FREE_ENABLED=true`,
`TRIBUNAL_PUBLIC_FREE_MODEL` (`openrouter/free` or an administrator-approved
`vendor/model:free`), `TRIBUNAL_PUBLIC_MAX_CALLS` (default 24), `TRIBUNAL_PUBLIC_MAX_RETRIES`
(default 2), `TRIBUNAL_PUBLIC_COOLDOWN_SECONDS` (default 300) and the reused
`OPENROUTER_API_KEY`. The public path uses only the official OpenRouter endpoint, rejects
paid models, arbitrary endpoints, browser overrides and cross-provider credential
inheritance, allows no paid fallback, and enforces one concurrent trial per process, a
shared 15 outbound requests per 60 seconds window, a per-trial call budget, one HTTP attempt
per invocation and a 300-second maximum trial duration. Readiness statuses and confirmation
are required; remaining provider quota is unknown unless the deployment exposes a lookup.

The Live Courtroom exposes the **Public free-only live** provider choice, a free-trial
confirmation, readiness status and the run button. `Start new trial` resets the session and
opens the Live Courtroom configuration; **Explore evidence** opens the evidence browser;
citation buttons resolve the underlying agreed fact immediately.

See [docs/provider-configuration.md](docs/provider-configuration.md) and
[docs/deployment.md](docs/deployment.md) for details.

## Public demo and live execution safeguards

The supported public deployment mode is `TRIBUNAL_PROVIDER=mock` with live execution disabled.
Live paid execution is a separate, explicitly authorized operator state and is **disabled by
default** unless enabled server-side.

- **Server-side live enablement:** `TRIBUNAL_LIVE_ENABLED` must be explicitly truthy
  (`true`, `1`, `yes`, `on`). Otherwise the UI returns `live_execution_disabled` before creating
  any provider client. CLI live commands apply the same server policy.
- **Allow-list and operator identity:** `TRIBUNAL_ALLOWED_OPERATORS` must be configured and the
  server-supplied `TRIBUNAL_OPERATOR_ID` must match it (case-insensitive normalized). The app
  rechecks authorization at execution time, not only while rendering controls.
- **Explicit confirmation:** the UI requires selecting **Live provider**, checking the
  confirmation box and clicking the enabled live-run control. Failed, unconfirmed or reset
  states never silently fall back to mock output.
- **Per-trial bounds:** default `TRIBUNAL_MAX_MODEL_CALLS=60` (hard cap 500; standard trial
  minimum 14), `TRIBUNAL_MAX_RETRIES=2` (max 5), timeout `TRIBUNAL_REQUEST_TIMEOUT=180` seconds,
  wall-clock cap `TRIBUNAL_MAX_TRIAL_SECONDS=900` seconds.
- **Process-local rate/concurrency:** default 3 live trial starts per minute
  (`TRIBUNAL_RATE_LIMIT_PER_MINUTE`, max 60) and 1 concurrent live trial
  (`TRIBUNAL_MAX_CONCURRENT_TRIALS`, max 8). Duplicate clicks are guarded per browser session.
- **Disclosure before spend:** the Live Courtroom shows the server-selected provider/model,
  states the minimum 14-call disclosure and warns that provider charges may apply. It does not
  claim pricing, availability or a cost estimate.
- **Sanitized failures:** provider response bodies, credentials and authorization headers are
  never persisted; partial role records remain while `results.json` and `report.md` are withheld.

**Honest limits:** rate/concurrency limits are in-memory and per worker; they reset on restart,
are not shared across replicas and do not replace a provider-side budget/spending ledger.
Streamlit Community Cloud does not provide per-user login to this app. Keep live execution
disabled on public deployments unless an external authenticated access layer and server-side
spending controls restrict who can reach it. See [deployment guide](docs/deployment.md).

## Deployment on Streamlit Community Cloud

The public demo requires no secrets. Import the repository in Streamlit Community Cloud, select
`streamlit_app.py` as the entry point and keep the app's Secrets without live credentials (or
explicitly set `TRIBUNAL_PROVIDER = "mock"` and `TRIBUNAL_LIVE_ENABLED = "false"`). Public
navigation and the offline demonstration make zero provider calls. `requirements.txt` remains
compatible with Streamlit Community Cloud.

For a controlled operator deployment, configure one provider's server-side key/model, an
allow-list, trusted operator identity and explicitly set `TRIBUNAL_LIVE_ENABLED = "true"`. Use
the placeholder-only templates [`.env.example`](.env.example) and
[`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example) as starting points; replace
every placeholder. The complete steps, TOML template, precedence, cloud setting notes and
shutdown instructions are in [docs/deployment.md](docs/deployment.md).

## Recorded live-trial approval workflow

Recorded replay is read-only and makes **zero model calls**. The default registry
`fixtures/recorded/index.json` is empty, which renders an honest unavailable state rather than a
fake trial. A fixture is displayed only if it was genuinely produced by an authorized live run,
completed, reviewed, sanitized, approved by the exercise leader and registered with the exact
manifest checksum.

High-level workflow (exact commands and metadata in
[fixtures/recorded/README.md](fixtures/recorded/README.md)):

1. Run an explicitly authorized live trial and keep its completed schema-v2 output directory.
2. Sanitize and manually review every artifact; deterministic redaction cannot prove arbitrary
   private text is gone. Never include keys, headers, provider bodies or server paths.
3. Obtain explicit approval from the exercise leader and record `approved_by`, `approved_at`
   and `source_note`.
4. Copy the fixture into a new directory under `fixtures/recorded/`, compute
   `manifest_sha256`, and add the schema-v2 registry entry with `index.json`.
5. Verify loader gates (`manifest_sha256`, `verify_manifest`, completed/live/reviewed/schema-v2
   state and separate verdicts) and replay with zero model calls.

## Experiments and evaluations

Saved-run experiments and evaluations use explicit provider selection and schema-v2 provenance.
Default temperature is 0.7 for case calls and 0 for graders/experiments unless specified. Every
artifact records model identity, prompt variants/hashes, seed where supported, temperature,
sample size, valid/invalid counts, review status, provider differences and same-model warnings.

| Command | Purpose | Prompt/parameter controls |
|---|---|---|
| `stability` | Repeat judge calls on the same four arguments | Fixed arguments; judge model/temperature; sample size `-n`. |
| `order` | Shuffle advocate order shown to judges | Fixed arguments; recorded orders; seed. |
| `ablation` | Compare judge prompt variants | `full`, `no_questions`, `name_only`, `bare`; no merged verdict. |
| `persona` | Grade advocate/judge profile adherence | Rubric items; grader model; same-model warning; worker bound. |
| `facts` | Grade claim discipline | Record/series/invented/out-of-bounds/hindsight labels; keyword warnings. |

`INVALID` outputs are excluded from valid counts, rates, agreement and majority. At least two
valid observations are required for rates/majority; ties and unavailable data are explicit.
Historical runs remain legacy/unreviewed and are never silently reinterpreted. No fabricated
human labels or empirical findings exist. The full design, call estimates, sample-size rules,
reporting template, same-model-bias cautions and human-review worksheet are in
[evaluation methodology](docs/evaluation-methodology.md).

## Command-line interface and batch runner

```sh
# Case run (offline mock shown); repeat/shuffle produce independent runs
TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/runs"
RUN=$(ls -d "$TMP"/runs/2* | sort | head -n 1)

# Saved-run experiments on the first recorded run
PYTHONDONTWRITEBYTECODE=1 python -m tribunal stability --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal order --provider mock --run "$RUN" -n 2 --seed 0
PYTHONDONTWRITEBYTECODE=1 python -m tribunal ablation --provider mock --run "$RUN" -n 2

# Evaluations over saved runs
PYTHONDONTWRITEBYTECODE=1 python -m tribunal persona --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal facts --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"

# Complete offline batch in a fresh temporary directory
OUT="$TMP/batch" N_RUNS=1 REPS=2 ABL=2 EXTRA="--provider mock" ./scripts/run_all.sh
```

CLI provider choices are `gemini` (default live when omitted), `openrouter`, `openai` (generic
`TRIBUNAL_BASE_URL`) and `mock`. `--advocate-model`, `--judge-model`, `--grader-model` override
the role model and take precedence over `--model`. `--base-url` and `--api-key` apply only to
the generic provider; managed providers reject redirected endpoints. `scripts/run_all.sh`
requires an explicit provider in `EXTRA`; live batch execution additionally requires
`ALLOW_LIVE=1` and the same server-side live policy (`TRIBUNAL_LIVE_ENABLED`, allow-list and
operator identity).

## Artifacts and audit bundle

Each new case writes schema-v2 provenance, manifest checksums, runtime metrics and safety
artifacts:

```text
runs/.../<run>/results.json          role records, attempts, review provenance, separate verdicts
runs/.../<run>/report.md             side-by-side report; no merged verdict
runs/.../<run>/manifest.json         artifact SHA-256 checksums and provenance
runs/.../<run>/metrics.json          timings and reported usage; unavailable values are explicit
runs/.../<run>/context.json          sanitized model-visible context per invocation
runs/.../<run>/call_log.jsonl        incremental lifecycle log (generate/review/repair/failure)
runs/.../<run>/evidence_trace.json   F1–F8 trace and claim reverse lookup
runs/.../<run>/isolation_report.json ISO-01–ISO-09 context-isolation checks
runs/.../<run>/experiments/*         stability, order_effect, ablation reports
runs/.../evals/*                     persona_fidelity and fact_discipline reports
```

Failed runs preserve available sanitized partial evidence but do not write `results.json` or
`report.md`. Verify integrity with `tribunal.audit.verify_manifest(run_dir)` and export a safe
ZIP with `tribunal.audit.export_audit_bundle(run_dir, out_path)`. Checksums prove artifact
integrity, not reproducible live generation or semantic truth. See
[runtime audit reference](docs/runtime-audit.md).

## GitHub Actions CI

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on `push` and `pull_request` on an
Ubuntu runner with Python 3.14, pinned runtime/dev dependencies, `permissions: contents: read`,
explicit `TRIBUNAL_PROVIDER=mock` and `TRIBUNAL_LIVE_ENABLED=false`, and **no provider
credentials or `secrets.` expressions**. Steps cover syntax/undefined-name lint (`ruff` with
critical error rules), offline pytest including Streamlit AppTest, an offline mock CLI batch
smoke in a temporary directory, and an AppTest navigation smoke across all six sections.

CI uses network only to install dependencies/actions; it makes no provider API calls. Action
versions use major release tags, not pinned commit SHAs; environments requiring SHA pinning
should review and pin them. No deployment job or paid credential is present.

## Testing and reproducibility

```sh
# Full offline suite; includes AppTest and Turn 05 readiness regressions
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider

# Focused Turn 05 acceptance tests
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/test_turn05_readiness.py

# Critical syntax/undefined-name lint used by CI
python -m ruff check --select E9,F63,F7,F82 tribunal tests streamlit_app.py
```

Tests never read `.env` or call the network. Turn 05 regressions cover Gemini/OpenRouter request
construction, provider switching, missing keys, unsupported config, no credential cross-send,
live-disabled default, unauthorized rejection, authenticated mocked-HTTP execution, bounded
retries/call limits, attribution corrections, simulated-review labeling, human-verification
distinctions, independent judgments, all seven context boundaries, replay integrity, redaction,
frontend disclosure sections and offline mock batch behavior. No existing test was weakened.

Clean-copy verification excludes ignored historical `runs/` artifacts so the suite proves the
tracked source is self-contained. Historical `runs/` files are hash-checked before/after work
and never overwritten or mass-edited. Reproducibility caveats and exact recorded outcomes are in
[final verification](docs/final-verification.md) and [Turn 05 verification](docs/verification/turn-05.md).

## Security and secret handling

- Never commit `.env`, `.streamlit/secrets.toml`, API keys, authorization headers or provider
  response bodies; they are gitignored and must never appear in prompts, reports, logs or ZIPs.
- `LLMError` messages and persisted attempts contain only sanitized categories and redacted
  messages. Provider HTTP error bodies are never read into persisted errors.
- `LLMConfig` representations and provenance snapshots omit API keys; deterministic redaction
  removes known key patterns but cannot prove arbitrary private text is absent.
- Live execution is disabled by default and requires server-side policy, an allow-list and
  explicit confirmation. Public demo mode is mock-only and credential-free.
- `.gitignore` excludes `.env`, `.streamlit/secrets.toml` and generated `runs/`; only
  placeholder-only public example files are tracked.
- The Research Lab has no public free-form filesystem path input and reads only server-approved,
  read-only sources with containment, symlink rejection and size/depth/entry bounds.

## Documentation map

| Document | Contents |
|---|---|
| [Case-pack compliance](docs/case-pack-compliance.md) | 16-slot page/reference traceability matrix, requirements, implementation, verification, status and remaining human/semantic verification. |
| [Deployment guide](docs/deployment.md) | Streamlit Community Cloud demo, protected operator live mode, TOML Secrets template, safeguards and limitations. |
| [Provider configuration](docs/provider-configuration.md) | Provider registry, endpoints, environment/Secrets keys, precedence, switching and error handling. |
| [Evaluation methodology](docs/evaluation-methodology.md) | Controlled experiments, prompt variants, call estimates, valid/invalid handling, same-model bias and human-review worksheet. |
| [Final verification](docs/final-verification.md) | Turn 05 red/green evidence, final suite, clean-copy/hash checks and remaining gaps. |
| [Turn 05 verification](docs/verification/turn-05.md) | Commands, observed outputs, failing-first record and boundary notes. |
| [Turn 05 development log](docs/development/turn-05.md) | Decisions, defects corrected, files and implementation details. |
| [Turn 06 verification](docs/verification/turn-06.md) | Offline suite, red/green evidence, lint, batch smoke, browser checks and remaining limitations. |
| [Turn 06 development log](docs/development/turn-06.md) | Public free-only lane design, quota/readiness enforcement, UI corrections and files changed. |
| [Requirements traceability](docs/requirements-traceability.md) | TRB requirement-to-code/test/evidence matrix. |
| [Runtime audit reference](docs/runtime-audit.md) | Artifact schemas, context capture, redaction and integrity verification. |
| [Recorded fixture process](fixtures/recorded/README.md) | Sanitization, approval, `manifest_sha256` registration and zero-call replay validation. |
| [Audit trail](AUDIT_TRAIL.md) | Historical review record and per-turn work products plus content hashes. |
| [Project context](CONTEXT.md) | Current architecture, configuration and remaining tasks. |
| [Artifact inventory](docs/artifact_inventory.md) | Historical baseline file inventory and hashes. |

## Project structure

```text
tribunal/                  standard-library runtime
  facts.py profiles.py     charge sheet, F1–F8 and 7 role profiles
  prompts.py validate.py   prompt builders and deterministic validators
  llm.py safeguards.py     provider registry/client, execution policy and limits
  pipeline.py audit*.py    orchestration, review gates, provenance, evidence and ZIP export
  demo.py recorded.py      curated synthetic demo and approved replay loader
  experiments.py evals.py  stability/order/ablation and persona/fact evaluations
  research_sources.py      approved-source discovery with containment bounds
  cli.py                   command-line entry point
  ui/                      six-section Streamlit interface
streamlit_app.py           Streamlit entry point
tests/                     offline pytest suite incl. Turn 05 regressions
scripts/run_all.sh         explicit-provider batch runner with live guard
fixtures/recorded/         empty approved-fixture index and process README
docs/                      deployment, methodology, compliance, verification and audit docs
.github/workflows/ci.yml   offline, mock-only least-privilege CI
requirements.txt           pinned Streamlit/Plotly runtime UI dependencies
requirements-dev.txt       pinned pytest/ruff development tooling
.env.example               placeholder-only local configuration example
.streamlit/                theme config and placeholder-only secrets example
```

## Limitations and remaining verification

- **No live provider call, live credential, deployment or paid request was exercised in Turn
  05.** Request construction, auth headers, live-disabled rejection and a mocked-HTTP live UI
  path were tested offline; real provider behavior, rate limits, billing/usage and failure
  behavior remain unverified until an authorized operator runs them.
- **No empirical model-quality claim and no human verification.** Curated text is synthetic
  prewritten content; deterministic validation, marker warnings and simulated review are not
  semantic approval, persona-fidelity proof or grader-accuracy evidence. Human semantic labels
  and inter-rater calibration remain outstanding.
- **Recorded fixtures are not present.** `fixtures/recorded/index.json` is empty; no fake live
  fixture was created or registered. The first approved sanitized live run still requires an
  operator and exercise-leader approval.
- **Public safeguard limits.** Rate/concurrency limits are process-local in memory, not a
  distributed spending ledger; there is no built-in user login in Streamlit Community Cloud.
  Keep live execution disabled on public deployments unless external authentication and
  provider-side budget controls are in place.
- **Page references.** The compliance matrix follows the supplied 16-page rendering. Use asset titles if your Word layout differs.
- **Accessibility.** Responsive AppTest/scripted viewport checks exist, but no formal
  WCAG/axe or screen-reader audit has been completed.
- **Future proposed work.** Manual per-draft approve/reject editing, durable cross-worker
  rate/cost accounting, formal accessibility audit and committed baseline/model-revision
  pinning remain proposed.

## Turn 06 status

Turn 06 adds the server-side public OpenRouter free-only lane (`tribunal/public_free.py`),
readiness/confirmation/quota enforcement at the configuration and request boundaries,
requested-vs-responding model recording, evidence browser navigation, evidence citation
resolution, research experiment filtering, start-new-trial navigation fixes and prompt
conciseness updates (`PROMPT_VERSION = "turn-06-v1"`). All 164 offline tests pass
(146 baseline + 18 new Turn 06 tests); Ruff critical checks and offline mock smoke checks
pass; desktop and mobile browser checks were exercised locally. Online behavior (real
OpenRouter free requests, 429/timeout/malformed responses, deployment Secrets) remains
unverified.

## Turn 05 status

Turn 05 implements final engineering and deployment readiness: provider-independent
Gemini/OpenRouter/generic configuration, public-demo and operator safeguards, evidence
attribution corrections, synthetic/simulated/human distinction labels, 16-slot asset-pack
compliance review, offline mock CI and deployment docs, recorded-trial approval workflow and
controlled evaluation methodology. All changes are uncommitted; historical `runs/` artifacts
and the empty recorded registry remain unchanged. See
[Turn 05 verification](docs/verification/turn-05.md) for exact commands, red/green outcomes,
fresh-checkout smoke results and hash checks, and
[requirements traceability](docs/requirements-traceability.md) for requirement status.

## Ownership and provenance

This is the TRB-JS-001 course exercise implementation. Historical baseline files were inventoried
on 2026-12-21 by Codex; the initial review recorded that no commit was available to establish
earlier historical authorship. The inventory and per-turn audit entries preserve that provenance
rather than inventing author, license or institutional claims. Current changes remain
uncommitted; no commit, push or deployment was authorized or performed.
