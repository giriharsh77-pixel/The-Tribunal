# CLAUDE.md — Tribunal project instructions

Read [AGENTS.md](AGENTS.md) first; it is the detailed agent guide for this repository.

## What this project is

A standard-library Python + Streamlit multi-agent tribunal for the TRB-JS-001 Jon Snow case:
4 independent advocates argue, then 3 independent judges rule. Verdicts are shown separately
and never merged. Offline mock execution is the default verification path.

## Key invariants

- Case inputs are transcribed in `tribunal/facts.py` and `tribunal/profiles.py`; editing the
  Word asset pack alone does not change runtime prompts.
- Facts are limited to F1–F8 and the HBO series through S8E6 at the decision moment. Exclude
  novels, interviews, fan theories and modern criminal law unless the exercise leader explicitly
  authorizes them. Background/subsequent events must not justify the decision.
- Label predictions, assumptions, unverified motivations and counterfactual alternatives.
- Deterministic validation catches structure and markers; it does not establish semantic truth.
- Model-visible prompts contain no `[ROLE:]` routing metadata. Mock routing is out-of-band.
- Every role draft is structurally validated and assignment-reviewed; failures preserve partial
  records, omit `results.json`/`report.md`, and use sanitized error metadata.
- Experiment metrics exclude `INVALID` observations from valid counts/rates/agreement/majority;
  require at least 2 valid observations for rates; report ties/unavailable explicitly.
- New artifacts use `schema_version: 2` with prompt hashes, execution mode and provenance. Legacy
  artifacts must be labeled as legacy/unreviewed, never silently reinterpreted.
- Never read or expose `.env`, keys, authorization headers or provider response bodies.
- Historical files under `runs/` are evidence: do not overwrite them.

## Common commands

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --out "$TMP/runs"
```

Use a temporary output directory for mock runs. Live configuration comes from `TRIBUNAL_*`
environment variables or `.env`; role model flags override `--model`. Defaults: 1,800 output
tokens; temperature 0.7 for case calls and 0 for graders.

## Where to work

| Path | Purpose |
|---|---|
| `tribunal/facts.py`, `profiles.py` | Case pack transcriptions and role profiles. |
| `tribunal/prompts.py` | Prompt builders, judge variants, shared rules. |
| `tribunal/llm.py` | Mock and OpenAI-compatible clients; sanitized errors and routing. |
| `tribunal/validate.py` | Deterministic structural and evidence checks/warnings. |
| `tribunal/pipeline.py` | Parallel orchestration, retries, partial failure persistence. |
| `tribunal/experiments.py` | Stability, order effect and ablation metrics. |
| `tribunal/evals.py` | Persona fidelity and fact discipline evaluations. |
| `tribunal/report.py` | Case and experiment Markdown rendering. |
| `tribunal/provenance.py` | Schema-v2 provenance, hashes, safe config snapshots. |
| `tribunal/cli.py`, `streamlit_app.py` | Command-line and web entry points. |
| `tests/` | Offline pytest suite and Turn 02 regressions. |
| `docs/` | Development, verification, traceability and historical inventory. |

## Working rules

- Add failing regression tests first; record red and green results.
- Use offline mock/scripted clients only; never make live calls or add dependencies beyond pytest
  for tests.
- Preserve review gates, separate verdicts, and legacy artifacts. Update tests only to remove
  obsolete defect-dependent hooks while keeping assertions meaningful.
- Record actual commands and outputs in verification records; no fabricated results.
- Do not commit or push unless explicitly authorized.

## Links

[AGENTS.md](AGENTS.md) · [SPECIFICATION.md](SPECIFICATION.md) · [CONTEXT.md](CONTEXT.md) ·
[AUDIT_TRAIL.md](AUDIT_TRAIL.md) · [Traceability](docs/requirements-traceability.md) ·
[Artifact inventory](docs/artifact_inventory.md) · [Turn 02 verification](docs/verification/turn-02.md)
