# The Tribunal — A Multi-Agent AI Judicial Reasoning System

**Author:** Harsh Giri
**Roll number:** P20260009
**Program:** MS in Artificial Intelligence, Plaksha University

**Live application:** <https://the-tribunal-harsh.streamlit.app>
**GitHub repository:** <https://github.com/giriharsh77-pixel/The-Tribunal>

## Evaluate the two versions

Open the [deployed application](https://the-tribunal-harsh.streamlit.app/), select **Case Dossier**
and click **Submit official charge sheet**. No upload is needed. In **Live Courtroom**, select
a version, inspect the seven assignments and confirm only if you want to make live requests.

| Version | Participant assignment | Public execution |
|---|---|---|
| 1 · Single LLM | One fixed model plays all four advocates and all three judges | Free models only |
| 2 · Seven LLMs | A different fixed model plays each participant | Four free advocates and three operator-funded judges when hybrid mode is enabled |

Both versions use the same case, participant profiles, evidence rules and validation workflow.
Read the four submissions in **Arguments** and the three independent rulings in **Judicial Chamber**.
Download the ZIP from **Audit Inspector** before leaving the session. For a walkthrough without
provider requests, choose the prewritten offline demonstration.

**Evidence as of 28 December 2026.** Both versions completed live trials on different prompt
revisions. Version 1 passed all applicable isolation checks. The earlier Version 2 archive
contains two failed isolation checks and conflicting review labels. These runs establish
completion and model assignments only. See the [submission evidence](SUBMISSION.md#live-execution-evidence)
and [evaluator guide](docs/evaluator-guide.md) for the limitations.

## 1. Project overview

The Tribunal is a multi-agent AI system for structured moral and political reasoning. It
implements the official TRB-JS-001 Jon Snow case asset pack: *Was Jon Snow justified in killing
Daenerys Targaryen on purpose?* The decision is restricted to what Jon knew at that moment and
what he could sensibly expect to happen next.

The project objectives are to:

- preserve the official charge sheet, facts, profiles and philosophical frameworks;
- obtain independent arguments and rulings rather than one merged model answer;
- enforce context isolation, evidence boundaries and auditable review gates;
- distinguish structural validation from semantic review;
- support reproducible offline experiments and honest limitations.

This is a course exercise in moral and political judgment, not a real legal proceeding. Novels,
interviews, fan theories, modern criminal law and hindsight are excluded unless the exercise
leader explicitly authorizes them.

## 2. Official asset-pack implementation

The runtime transcribes the official Word asset pack into:

- `tribunal/facts.py`: case identity, F1–F8, six open questions, evidence rules and source limits;
- `tribunal/profiles.py`: four advocate profiles, three judge profiles, nine books, years and
  bibliography links;
- `tribunal/prompts.py`: role-specific prompts, schemas, evidence rules and prompt variants.

The implementation preserves the three philosophical frameworks without impersonating the
historical thinkers or claiming to know their personal verdicts.

## 3. Seven-agent architecture

Four advocates run independently, followed by three independent judges:

- **Defense:** Jon Snow and Tyrion Lannister.
- **Prosecution:** Daenerys Targaryen and Grey Worm.
- **Judge A:** Kant-inspired Duty and Right.
- **Judge B:** Mill-inspired Harm and Liberty.
- **Judge C:** Arendt-inspired Power and Responsibility.

```mermaid
flowchart TD
    A[Official charge sheet and role profiles]
    A --> J[Jon Snow<br/>Defense advocate]
    A --> T[Tyrion Lannister<br/>Defense advocate]
    A --> D[Daenerys Targaryen<br/>Prosecution advocate]
    A --> G[Grey Worm<br/>Prosecution advocate]
    J --> V[Accepted advocate arguments<br/>in recorded order]
    T --> V
    D --> V
    G --> V
    V --> K[Judge A<br/>Kant-inspired]
    V --> M[Judge B<br/>Mill-inspired]
    V --> R[Judge C<br/>Arendt-inspired]
    K --> O[Separate verdicts and audit artifacts]
    M --> O
    R --> O
```

Advocates receive the same charge sheet and only their own profile. Judges receive the same
charge sheet and all four accepted arguments in the recorded order, but never another judge’s
ruling. Verdicts are displayed separately and are never merged into a majority or official
winner.

## 4. Reasoning and review controls

### Context isolation

The pipeline runs advocates in parallel, then judges in parallel. Deterministic ISO-01–ISO-09
checks inspect captured model-visible contexts. These checks verify recorded isolation boundaries;
they do not prove hidden provider behavior or semantic fairness.

### Evidence-grounded reasoning

Every substantive argument point and judicial reason cites F1–F8. Predictions, assumptions,
unverified motivations and counterfactual alternatives must be labeled. Profile admissions are
not silently converted into independent evidence.

### Structural validation, semantic review and repair

Standard academic execution parses and validates each response. A rejected draft can be
corrected within the retry budget. A completed run requires four accepted advocate submissions
and three accepted rulings. It uses at least seven generation calls and skips auxiliary
semantic review. A structural pass does not establish factual or philosophical correctness.

Enhanced review adds a separate assignment check for each participant. A corrected draft
must pass validation and a fresh review. Simulated reviews never grant semantic approval.

Normal full-profile trials require profile-aware admission IDs, tone, all six advocate
open-question responses, all five assigned judicial questions and judicial limits. Legacy
artifacts and intentional ablations retain their documented compatibility behavior. Failed or
incomplete trials preserve sanitized diagnostics but do not publish completed reports.

## 5. Experiments and evaluations

The repository includes:

- **Stability:** repeated judge calls over fixed arguments and order.
- **Advocate-order experiment:** changes the order shown to judges.
- **Ablation:** compares `full`, `no_questions`, `name_only` and `bare` judge prompts.
- **Persona fidelity:** grades role-specific behavior.
- **Factual discipline:** classifies record, series-supported, labeled guess, invented,
  out-of-bounds and hindsight claims.

Offline mock and curated results are explicitly synthetic, non-empirical and not human verified.
Invalid observations are excluded from rates and agreement; raw observations remain available.

## 6. Streamlit application

The application has six sections:

1. Case Dossier
2. Live Courtroom
3. Arguments
4. Judicial Chamber
5. Research Lab
6. Audit Inspector

The UI supports:

- a zero-call curated offline demonstration;
- deterministic mock execution;
- explicitly gated private live execution;
- public OpenRouter execution with free-only and authorized hybrid configurations;
- read-only recorded replay when an approved fixture exists.

The recorded-fixture registry is intentionally empty. No genuine live trial was fabricated or
registered.

## 7. Providers and safeguards

Supported provider paths are:

- **Google Gemini:** private live provider, configured server-side.
- **Public OpenRouter:** Version 1 stays free-only. Version 2 can use an explicit paid judge allowlist.
- **Generic OpenAI-compatible endpoint:** controlled deployment option.
- **Mock:** offline curated synthetic demonstration.

Live execution is disabled by default. Safeguards include explicit confirmation, operator
authorization, bounded calls and retries, request timeouts, rate/concurrency limits, cooldowns,
duplicate-run protection, fixed managed endpoints and sanitized failures. Public OpenRouter
defaults include a 24-call budget, two retries and a 300-second cooldown.

No API keys, authorization headers or provider response bodies should appear in prompts, logs,
reports or audit bundles.

## 8. Installation and local execution

The project uses Python 3.14 in CI. Runtime dependencies are pinned in `requirements.txt`:
Streamlit 1.64.0 and Plotly 6.5.0. Development dependencies are in
`requirements-dev.txt`.

```sh
git clone https://github.com/giriharsh77-pixel/The-Tribunal.git
cd The-Tribunal
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
```

Run the offline UI:

```sh
python -m streamlit run streamlit_app.py
```

Run one or two offline cases:

```sh
TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --out "$TMP/runs"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/batch"
```

Dual-version execution (Turn 07A) — the two versions differ only in participant model
assignment; everything else is identical:

```sh
# Version 1: one explicitly selected model for all seven participants
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock \
  --execution-version single_llm --model mock:demo-model --out "$TMP/v1"

# Version 2: one explicitly selected model per participant (all seven required)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock \
  --execution-version multi_llm --reviewer-model mock:demo-reviewer \
  --model-jon mock:demo-jon --model-tyrion mock:demo-tyrion \
  --model-daenerys mock:demo-daenerys --model-grey_worm mock:demo-greyworm \
  --model-kant mock:demo-kant --model-mill mock:demo-mill \
  --model-arendt mock:demo-arendt --out "$TMP/v2"
```

Duplicate, missing, unknown or malformed assignments are rejected before any output directory
is created, and automatic routing selectors such as `openrouter/free` are refused because they
cannot guarantee which model answers. Omitting `--execution-version` keeps the original
single-provider command. See [Turn 07A verification](docs/verification/turn-07a.md).

No credentials or `.env` file are needed for mock execution.

## 9. Environment configuration

Use only placeholder templates until an authorized operator is ready:

- [`.env.example`](.env.example)
- [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example)
- [`docs/provider-configuration.md`](docs/provider-configuration.md)
- [`docs/deployment.md`](docs/deployment.md)

Never commit `.env`, `.streamlit/secrets.toml`, keys or authorization headers.

## 10. Testing and reproducibility

Full offline suite:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
```

Critical lint:

```sh
python -m ruff check --select E9,F63,F7,F82 tribunal tests streamlit_app.py
```

Saved-run research commands:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m tribunal stability --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal order --provider mock --run "$RUN" -n 2 --seed 0
PYTHONDONTWRITEBYTECODE=1 python -m tribunal ablation --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal persona --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal facts --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
```

The final Turn 06C evidence is [docs/verification/turn-06c.md](docs/verification/turn-06c.md):
**167 tests passed in 72.86s**, with critical Ruff checks passing. This is offline evidence only.

Turn 07A evidence is [docs/verification/turn-07a.md](docs/verification/turn-07a.md):
**191 tests passed in 56.00s**, critical Ruff checks passing, plus mock CLI smoke for both
execution versions. Still offline evidence only — no live provider call was made.

Turn 07B integrates the public OpenRouter free-only lane with the dual-version routing
(Version 1: one `vendor/model:free` for all seven participants; Version 2: seven distinct
`vendor/model:free` identifiers, one per participant, plus a shared reviewer model). Evidence:
[docs/verification/turn-07b.md](docs/verification/turn-07b.md):
**239 tests passed in 60.46s**, mock CLI smoke for both versions, shared-quota and
identity-verification coverage, version-aware zero-network readiness, and audit/provenance
capture. Still offline evidence only — no live provider call was made.

## 11. Audit artifacts and traceability

Completed runs produce:

```text
results.json          aggregate role records and separate verdicts
report.md             downloadable case report
manifest.json         checksums and provenance
metrics.json          timing and usage metadata
context.json          sanitized model-visible contexts
call_log.jsonl        generation/review/repair lifecycle
evidence_trace.json   F1–F8 claim/citation trace
isolation_report.json ISO-01–ISO-09 checks
advocates/*.json      advocate attempts and reviews
judges/*.json         judge attempts and reviews
```

See [docs/case-pack-compliance.md](docs/case-pack-compliance.md),
[docs/requirements-traceability.md](docs/requirements-traceability.md) and
[docs/runtime-audit.md](docs/runtime-audit.md).

## 12. Directory structure

```text
tribunal/                  runtime package
  facts.py profiles.py     case record and role profiles
  prompts.py validate.py   prompts and validators
  llm.py public_free.py    providers and public free lane
  pipeline.py audit*.py    orchestration and audit artifacts
  demo.py recorded.py      synthetic demo and replay gates
  experiments.py evals.py  research experiments and evaluations
  ui/                      six-section Streamlit UI
streamlit_app.py           application entry point
tests/                     offline regression suite
scripts/run_all.sh         bounded batch runner
fixtures/recorded/         approved replay registry and instructions
docs/                      compliance, deployment and verification records
runs/                      ignored generated/historical artifacts
```

## 13. AI-assisted development methodology

Development used OpenCode with explicit repository instructions in `AGENTS.md` and
`CLAUDE.md`. Work was organized by build turns with failing-first regression tests, isolated
offline verification, prompt/provenance tracking and sanitized audit artifacts.

The current coding-model attribution is `openai/gpt-5.6-luna-fast`. The model switch was made
because of previous coding-model quota limitations. This coding model is distinct from any
runtime model recorded in Tribunal experiments or live-provider configuration. Historical model
attribution is preserved in the audit trail.

## 14. Known limitations and future improvements

- The latest review-label correction has live evidence for Version 1 only.
- No independent human semantic/persona labels or inter-rater calibration exist.
- No approved genuine recorded trial exists; replay remains honestly unavailable.
- Deterministic validation and model review cannot prove semantic truth.
- The hybrid spending allowance resets on restart and is separate for each process.
- No formal WCAG, axe or screen-reader audit has been completed.
- Manual per-draft approval, durable distributed rate accounting, authentication and CI action
  SHA pinning remain future improvements.

## 15. References and acknowledgements

- Official *The Tribunal: The Jon Snow Case Asset Pack*, Assets 01–08, Version 1.0.
- HBO *Game of Thrones*, Season 8 Episodes 5–6.
- Immanuel Kant, John Stuart Mill and Hannah Arendt works listed in the official bibliography.
- Plaksha University course context and project brief.
- Streamlit, Plotly, Python, pytest and Ruff communities.

See the complete source list and hyperlink targets in the Case Dossier and
`tribunal/profiles.py::BIBLIOGRAPHY`.

## 16. Report status

Reports distinguish synthetic/prewritten content, model-generated review, simulated review and
human verification. The default synthetic demonstration is not a live model result and is not
human verified. Incomplete executions retain sanitized diagnostics but do not publish a completed
case report.

## 17. Release checklist

Before submission, run the offline test and Ruff commands above, inspect `git diff --check`,
confirm that no credentials or generated `runs/` files are staged, and verify that the deployed
page remains in its intended configuration. Do not enable live execution without authorization,
external access control and provider-side spending limits.

## 18. Acknowledgements

This project acknowledges the official course asset pack, Plaksha University course context,
the creators of *Game of Thrones*, and the open-source Python, Streamlit, Plotly, pytest and Ruff
projects used by the implementation.

## Historical implementation notes

Turn 07D adds a controlled, session-scoped Version Comparison view in Research Lab.
It compares only completed same-mode Version 1 and Version 2 records, preserves separate
judicial verdicts, reports missing provenance as unavailable, and exports sanitized JSON,
CSV, and Markdown summaries. It is descriptive research support, not evidence of model
quality or causal superiority.

Turn 07E corrected the comparison contract against genuine routed mock artifacts, including
canonical identity/count/order fields, seven-role assignment validation, and honest missing
metric behavior. The full offline suite passed 264 tests; live and browser verification were
not performed.

Turn 08A adds sanitized provider-failure diagnostics and configurable public-free limits.
Provider failures retain their category in attempts and failed audit manifests; no live
provider verification was performed during this turn.

Turn 08C records three genuine structured-output diagnostics and strengthens JSON/reasoning
controls and prompt contracts. Valid JSON that lacks mandatory Tribunal fields remains a
validation rejection; no fields are fabricated.
