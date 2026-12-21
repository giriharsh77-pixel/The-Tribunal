# AGENTS.md — Tribunal project guide

## Project objective

Maintain and extend a standard-library Python + Streamlit multi-agent tribunal for the
TRB-JS-001 Jon Snow case. The system must produce auditable, independently reasoned advocate
arguments and judge rulings, preserve separate verdicts without merging them, and keep all
offline checks reproducible. Correctness and traceability take priority over new surface area.

## Architecture

- **Inputs**: Python transcriptions of the course case pack in `tribunal/facts.py` (facts
  F1–F8, charge sheet, evidence rules) and `tribunal/profiles.py` (4 advocates, 3 judges).
  Editing the Word asset pack alone does not change runtime prompts.
- **Prompts**: `tribunal/prompts.py` builds role-specific system prompts and shared user
  messages. Routing metadata for the deterministic mock is out-of-band (`tribunal/llm.py`);
  it never appears in model-visible text. Judge variants: `full`, `no_questions`, `name_only`,
  `bare`.
- **Execution**: `tribunal/pipeline.py` runs 4 advocates in parallel, then 3 judges in parallel.
  Each draft is structurally validated and then reviewed against its assignment before judging
  or report publication. Every attempt is persisted with raw output (when available), warnings,
  validation errors and sanitized provider-failure metadata.
- **Clients and validation**: `tribunal/llm.py` provides the OpenAI-compatible HTTP client and
  deterministic mock; `tribunal/validate.py` provides deterministic structural/evidence checks
  and warnings. Deterministic warnings are leads, not proof of semantic truth.
- **Outputs**: `tribunal/report.py` renders a side-by-side case report and experiment reports.
  `tribunal/experiments.py` implements stability, order effect and ablation over saved runs.
  `tribunal/evals.py` implements persona-fidelity and fact-discipline evaluations.
  `tribunal/provenance.py` supplies schema-v2 provenance, prompt hashes and safe config snapshots.
- **Web**: `streamlit_app.py` uses the same client factory, pipeline and report renderer.

## Directory responsibilities

| Path | Responsibility |
|---|---|
| `tribunal/` | Runtime package: case facts, profiles, prompts, clients, validators, orchestration, experiments, evaluations, provenance and reporting. |
| `tests/` | Offline pytest suite. `test_pipeline.py` holds baseline behavior; `test_turn02_regressions.py` holds failing-first regression coverage. |
| `scripts/` | Batch runner (`scripts/run_all.sh`). Default output paths are configurable with `OUT`; use a temporary `OUT` for dry runs. |
| `docs/` | Development logs, verification records, requirements traceability and the historical file inventory. |
| `runs/` | Historical and generated artifacts. Ignored by Git. Existing `runs/` artifacts are evidence and must not be overwritten or mass-edited. |

## Commands

Run from the project root. Use `PYTHONDONTWRITEBYTECODE=1` and disable the pytest cache when
recording clean evidence.

```sh
# Offline test suite (no live calls)
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider

# Offline mock case + experiments + evaluations in a temporary directory
TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/runs"
RUN=$(ls -d "$TMP"/runs/2* | sort | head -n 1)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal stability --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal order --provider mock --run "$RUN" -n 2 --seed 0
PYTHONDONTWRITEBYTECODE=1 python -m tribunal ablation --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal persona --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal facts --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
```

Live calls require `TRIBUNAL_BASE_URL`, `TRIBUNAL_API_KEY` (if the provider needs one) and
`TRIBUNAL_MODEL`, or `.env` in the project root. Never run live calls as part of offline tests
or echo secrets in logs. Role overrides (`--advocate-model`, `--judge-model`, `--grader-model`)
take precedence over `--model`. Defaults: 1,800 output tokens, temperature 0.7 for case calls
and 0 for graders/experiments unless specified.

## Coding standards

- Runtime code uses the Python standard library only; pytest is the test dependency.
- Preserve the existing module boundaries and schema style. New or changed run/experiment/eval
  artifacts use `schema_version: 2` and explicit provenance; never silently reinterpret legacy
  artifacts.
- Use `tribunal.provenance` helpers for timestamps, prompt hashes, execution mode and sanitized
  client snapshots.
- Never put routing metadata such as `[ROLE:...]` or internal keys into model-visible prompts.
- Keep `[ROLE:]` fallback parsing only for direct legacy mock calls; pipeline/CLI/evals must use
  out-of-band routing.
- Make failures explicit and sanitized. Save partial role records before raising; do not write
  `results.json` or `report.md` for an incomplete case.
- Update docs alongside behavior; distinguish current behavior, partial implementation and
  proposed work.

## Seven-agent protocol

The tribunal has seven independent agents:

1. Four advocates — Jon Snow and Tyrion Lannister for the defense; Daenerys Targaryen and Grey
   Worm for the prosecution. Each receives only their own profile plus the shared charge sheet,
   argues only their side, and never sees another advocate's draft.
2. Three judges — Judge A (Kant-inspired), Judge B (Mill-inspired), Judge C (Arendt-inspired).
   Each sees the same charge sheet and all four arguments in the recorded order, never another
   judge's ruling. Each applies its assigned lens and limits.
3. Each structurally valid draft receives a separate assignment-aware review before it is used
   or published. A failed review, exhausted validation or incomplete stage stops the case and
   withholds the aggregate report.
4. The case report lists verdicts separately and never computes or presents a merged official
   verdict. Stability, order-effect and ablation outputs are research observations by the same
   or specified judge client, not official merged rulings.

## Evidence restrictions

- Fact sources are the agreed charge sheet (F1–F8) and the HBO TV series through S8E6, limited at
  the decision moment to what Jon could reasonably know then.
- Decision-time evidence restriction takes precedence over character background. Background
  details and subsequent events are orientation only and must not justify the killing.
- Novels, interviews, fan theories and modern criminal law are prohibited unless the exercise
  leader explicitly authorizes them by saying so clearly; prohibited sources otherwise remain
  disabled. The pack's leader-exception sentence is retained in `tribunal/facts.py`.
- Predictions, unverified motivations, assumptions and counterfactual alternatives must be
  explicitly labeled where they appear; a label elsewhere does not cover them.
- Deterministic validation detects malformed structure, bad fact IDs, wrong types, closing
  length, Arendt slogan use and marker-based evidence warnings. It cannot prove semantic truth
  or that a cited fact supports a claim; that remains reviewed semantically and flagged as a
  limitation.

## Testing expectations

- Add failing regression tests before fixing a confirmed defect, run them to record a genuine
  red result, then implement and record the green result.
- Use offline mock or scripted clients; tests must not make network calls or read `.env`.
- Cover success, validation rejection, retry exhaustion, provider failure persistence,
  sanitization, prompt anonymity, invalid observation handling, provenance warnings and legacy
  artifact labeling.
- Do not weaken assertions to make tests pass. Update legacy test hooks only when the old hook
  depended on a removed defect (for example, a leaked role marker), preserving the behavior
  asserted.
- Keep historical artifacts untouched and verify their hashes when a task touches shared paths.

## Security requirements

- Never read, print, commit or expose `.env`, API keys, authorization headers or provider
  response bodies. `.env` is gitignored.
- `LLMError` messages, saved attempts and logs must contain only sanitized error categories and
  redacted messages. `LLMConfig` repr and snapshots must omit API keys.
- Raw provider bodies must not be read into persisted error messages; HTTP errors are reduced to
  status/host/category.
- Do not include credentials or secret-bearing URLs in prompts, reports, docs, screenshots or
  test fixtures. Test secrets must be obvious fake strings.
- Live provider calls require explicit operator action; mock mode bypasses live configuration.

## Commit-before-agent-run requirement

Before starting any agent or model run, the repository state being evaluated must be committed
or, when commits are not permitted, recorded with exact content hashes and a diff against the
baseline. Never treat uncommitted edits as a reproducible baseline. If no commit exists for a
historical artifact or no commit is allowed in a task, document that limitation instead of
inventing provenance. Do not create commits or push unless the task explicitly authorizes it.

## Definition of done

A task is done only when:

- The requirements are implemented without secret leakage, merged verdicts or weakened reviews.
- Failing-first regression tests exist, the original red run is recorded, and the final offline
  suite passes with genuine command output.
- Mock CLI/batch smoke checks pass in temporary directories and historical `runs/` artifacts are
  unchanged (hash-checked when possible).
- Documentation, traceability, development log, verification record and audit trail reflect
  actual behavior and explicit remaining limitations.
- No secrets, credentials or live provider data appear in changed files; no unrequested commit
  or push has been made.

## Links

- [Specification](SPECIFICATION.md)
- [Project context](CONTEXT.md)
- [Audit trail](AUDIT_TRAIL.md)
- [Requirements traceability](docs/requirements-traceability.md)
- [Historical artifact inventory](docs/artifact_inventory.md)
- [Turn 02 development log](docs/development/turn-02.md)
- [Turn 02 verification](docs/verification/turn-02.md)
- [README](README.md)
