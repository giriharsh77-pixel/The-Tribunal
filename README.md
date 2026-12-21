# Tribunal - Jon Snow case (TRB-JS-001)

A multi-agent pipeline: 4 advocates argue independently, then 3 judges rule independently.
Verdicts are **never merged**. Standard library only: nothing to install (`pytest` only for tests).

```
charge sheet -> Jon / Tyrion / Daenerys / Grey Worm   (4 separate calls)
             -> Judge A Kant / B Mill / C Arendt       (3 separate calls, each sees all 4 arguments)
             -> results.json + report.md               (verdicts side by side, no overall verdict)
```

## 0. Setup

```bash
unzip tribunal_project.zip && cd tribunal_project
python3 --version            # 3.9+
export TRIBUNAL_BASE_URL="<OpenAI-compatible base url, usually ends in /v1>"
export TRIBUNAL_API_KEY="<key>"
export TRIBUNAL_MODEL="<model id>"
```
Alternatively, copy `.env.example` to `.env` and fill in the three values. The CLI loads `.env`
from the current working directory; explicitly exported environment variables take precedence.

Set `TRIBUNAL_BASE_URL` to an API root ending in `/v1`, or to a full `/chat/completions` or
`/responses` URL when the model requires that API family. The client supports both OpenAI Chat
Completions and Responses request/response formats. OpenCode Muse Ember 1.1 uses
`https://opencode.ai/inference/openai/v1/responses`; OpenCode Chat Completions models use
`https://opencode.ai/inference/openai/v1/chat/completions`. Choose a model and endpoint listed
together by the provider. OpenCode free-tier chat models reject requests from external clients with
HTTP 403 even when the API key is valid; use an account eligible for external API use and a model
available to it. See the
[OpenCode inference API docs](https://opencode.ai/docs/console/api/inference/) for current model
eligibility and endpoint details.

Other examples include OpenRouter's OpenAI-compatible API, Gemini's OpenAI-compatible endpoint,
vLLM on the HPC `http://<node>:8000/v1`, and Ollama `http://localhost:11434/v1`.

For Gemini thinking models, set `TRIBUNAL_MAX_TOKENS=8192` and
`TRIBUNAL_REASONING_EFFORT=low` if the model returns an empty answer. The token limit includes
thinking and visible output for supported Gemini models. These settings can also be passed as
`--max-tokens 8192 --reasoning-effort low` to a CLI command. Reasoning effort is only sent when
configured; leave it unset for providers that do not support it.

Free dry run of everything, no API: add `--provider mock` to any command, or `EXTRA="--provider mock"`.
Tests: `pip install pytest && pytest tests/`.

## 1. One command for everything

```bash
OUT=runs/exp1 N_RUNS=5 REPS=10 GRADER_MODEL=<stronger-model-id> ./scripts/run_all.sh
```

## 2. Step by step

| # | Command | What it answers | Calls (approx.) |
|---|---------|-----------------|-----------------|
| 1 | `python -m tribunal run --repeat 5 --shuffle --out runs/exp1` | The basic case, 5 independent runs | 70 |
| 2 | `python -m tribunal stability --run <run1> -n 10` | Judge disagreement and consistency | 30 |
| 3 | `python -m tribunal order --run <run1> -n 10` | Advocate order effect | 30 |
| 4 | `python -m tribunal ablation --run <run1> -n 5` | Judge prompt ablation: full / no_questions / name_only / anonymous bare | 60 |
| 5 | `python -m tribunal persona --runs runs/exp1/2* --out runs/exp1/evals` | Persona fidelity | 35 |
| 6 | `python -m tribunal facts --runs runs/exp1/2* --out runs/exp1/evals` | Fact discipline | 35 |

`<run1>` is the first folder in `runs/exp1/` (names start with a timestamp).
Use `--advocate-model`, `--judge-model`, `--grader-model` to give each role a different model.
Stability tests need temperature above 0 (default is 0.7); graders default to 0.

## 3. Where the results land

```
runs/exp1/<run>/report.md                      verdict table, rulings, arguments
runs/exp1/<run>/results.json                   role records with schema-v2 provenance
runs/exp1/<run>/call_log.jsonl                 incremental per-call lifecycle log
runs/exp1/<run>/context.json                   exact sanitized model-visible inputs per call
runs/exp1/<run>/isolation_report.json          ISO-01..09 context-isolation checks
runs/exp1/<run>/evidence_trace.json            F1..F8 trace and claim reverse lookup
runs/exp1/<run>/metrics.json                   timings, calls, reported usage, citations
runs/exp1/<run>/manifest.json                  artifact checksums and provenance
runs/exp1/<run>/experiments/stability.md       (+ .json)
runs/exp1/<run>/experiments/order_effect.md
runs/exp1/<run>/experiments/ablation.md
runs/exp1/evals/persona_fidelity.md            (+ .json)
runs/exp1/evals/fact_discipline.md
```
Failed or partial runs keep available audit artifacts and individual role records but do not
write `results.json` or `report.md`. Verify artifact integrity with
`tribunal.audit.verify_manifest(run_dir)` and create a safe ZIP with
`tribunal.audit.export_audit_bundle(run_dir, out_path)`. See
[docs/runtime-audit.md](docs/runtime-audit.md) for artifact schemas and limits.
In a normal case run, each structurally valid argument or ruling receives a separate asset-pack review by the same role model at temperature 0. The reviewer sees the assignment, original input and one draft. It checks evidence (including individual predictions), role obligations, and the substance of the required fields. Findings go back to the author for revision. Each role JSON retains the review and validation attempts. Exhausted validation stops the case before a final report is written.

A first-pass success uses 14 calls per case (seven drafts and seven reviews). Retries add calls. The three judge experiments measure the supplied prompt variants directly without the case review step. Mock reviews exercise the workflow with fixed responses. Live reviews express model judgments and can miss violations.

## 4. How each experiment works

1. **Judge disagreement.** `stability` repeats the same input; reports each judge's verdict counts,
   how often all three agree, pairwise agreement and the joint verdict patterns.
2. **Order effects.** `order` shows the same four arguments in different orders and checks if verdicts move.
3. **Persona fidelity.** `persona` has a grader model check the "Must admit" / "Must not" rules
   (Tyrion's own responsibility, Grey Worm not defending the prisoner executions, and so on) and the
   judges' "Limits". Rubrics live in `tribunal/evals.py`.
4. **Fact discipline.** `facts` has a grader list every factual or predictive claim and label it:
   record, series-supported, labeled guess, unlabeled guess, invented, out-of-bounds, hindsight.
   A keyword scan for novels/interviews/fan theories/criminal law runs automatically as well.
5. **Ablation.** `ablation` compares four judge prompts: `full` (profile + books + question
   block), `no_questions` (question block removed), `name_only` (judge name/title only) and
   `bare` (anonymous generic judge whose model-visible prompt is identical across all three
   judge slots). Model-visible prompts contain no routing metadata; mock routing is out of band.
   `INVALID` outputs are excluded from valid counts, rates, agreement and majority; a majority
   needs at least 2 valid observations per judge, and ties/unavailable states are explicit.

## 5. Honest limits

- Graded experiments (3, 4) depend on the grader model. Use a strong, different model and hand-label
  about 20 graded items to report grader agreement. New evaluation artifacts warn when the
  grader model matches the generator model and recommend human checking; human calibration
  templates exist in `tribunal/calibration.py` but no human labels are recorded yet.
- Context-isolation checks inspect captured model-visible inputs and provenance only; they do not
  prove internal model independence or semantic fairness. Evidence trace records citation links
  and label leads only; semantic support remains unverified until human review.
- Deterministic secret redaction covers known credential patterns and never persists hidden
  reasoning/CoT, request headers or provider response bodies; it cannot guarantee detection of
  arbitrary private text. Manifest checksums prove artifact integrity, not reproducible live
  generation.
- With few repeats, rates are rough. Report counts (e.g. 7/10), not only percentages. Rates
  require at least 2 valid observations and invalid outputs are excluded, not counted as verdicts.
- Mock runs only prove the plumbing works, never report mock numbers.
- Historical runs/evals predate schema-v2 provenance and may contain old prompt markers; new
  reports label legacy artifacts as legacy/unreviewed without reinterpreting their values.

## Files

```
tribunal/facts.py         charge sheet, facts F1..F8, evidence rules
tribunal/profiles.py      4 advocate + 3 judge profiles (copied from the pack)
tribunal/prompts.py       prompt builders (judge variants: full / no_questions / name_only / bare)
tribunal/llm.py           OpenAI-compatible client, mock client, sanitized errors, JSON extraction
tribunal/validate.py      structural and evidence validators/warnings
tribunal/pipeline.py      orchestration, retries, review gates, partial failure persistence
tribunal/audit.py         trial audit writer, context/call log capture and finalization
tribunal/audit_analysis.py  isolation checks, evidence trace and runtime metrics
tribunal/audit_bundle.py  manifest checksums, integrity verification and safe ZIP export
tribunal/calibration.py   human-review calibration templates and agreement helpers
tribunal/experiments.py   stability, order effect, ablation (valid-only metrics)
tribunal/evals.py         persona fidelity and fact discipline (LLM-graded + provenance)
tribunal/provenance.py    schema-v2 provenance, prompt hashes, safe config snapshots
tribunal/report.py        markdown reports (case, experiments, legacy labels)
tribunal/cli.py           command line
scripts/run_all.sh        runs everything
tests/test_pipeline.py    baseline pytest suite (mock model)
tests/test_turn02_regressions.py  Turn 02 correctness regressions
tests/test_turn03_runtime_audit.py  Turn 03 runtime audit bundle regressions
tests/test_turn03_isolation_evidence.py  Turn 03 isolation/evidence regressions
docs/runtime-audit.md     artifact schemas, execution flow, limits and verification commands
```

## Streamlit interface

Install with `python -m pip install -r requirements.txt` and start the app with
`python -m streamlit run streamlit_app.py`. Select **Run live tribunal** to use the
configured provider. If that run fails, **Use mock fallback** becomes available.
The fallback requires a separate click and labels its results as simulated.
The session preserves a sanitized audit ZIP bundle and offers it as **Download audit bundle
(ZIP)** alongside the report and JSON audit trail before you leave the browser session.

For Streamlit Community Cloud, select this repository and `streamlit_app.py` as
the entry point. Configure the same top-level `TRIBUNAL_*` settings described above
in the app's Secrets settings using TOML syntax.
