# Evaluation methodology

[Specification](../SPECIFICATION.md) · [Context](../CONTEXT.md) · [Provider configuration](provider-configuration.md) ·
[Deployment](deployment.md) · [Final verification](final-verification.md)

This document defines how controlled experiments and evaluations are run, recorded and
interpreted. The goal is **reproducible evidence with explicit limits**, never a combined or
official verdict and never fabricated human labels or empirical results.

## 1. Scope and non-goals

The tribunal produces three **separate** judge verdicts (`JUSTIFIED` or `NOT JUSTIFIED`). It does
not compute a merged verdict, majority ruling, consensus, winner or single official answer. The
stability, order-effect and ablation commands report research observations per judge and pairwise
agreement; they do not create an aggregate judgment.

- **Synthetic demonstration vs empirical measurement:** mock and curated synthetic runs prove
  offline plumbing and presentation only. Their artifacts carry `synthetic: true`,
  `empirical_measurement: false`, `evidence_class: synthetic_deterministic_demo` and
  `human_verification: not_performed`. Never report mock rates as model findings.
- **Model-generated observations:** live provider experiments are recorded observations, not
  human-verified truth. They carry same-model warnings where applicable and
  `human_verification: not_performed` until an actual human review is added.
- **No claims of semantic proof:** deterministic validation and keyword markers detect
  structure and leads; they do not prove that a cited fact supports a claim or that a grader is
  accurate.

## 2. Controlled inputs and recorded provenance

Experiments reuse the **same four accepted advocate arguments** from one saved run directory.
The input arguments and their recorded `advocate_order_shown_to_judges` are fixed; the judge
call is the controlled variable in stability, order and ablation. All new artifacts use
`schema_version: 2` and record:

- effective provider and model identity (`provider_config`, judge/grader/generator models);
- `execution_mode` (`mock` vs `live`) and synthetic/empirical/human-verification flags;
- prompt version and prompt hashes/variant (`full`, `no_questions`, `name_only`, `bare`);
- temperature and seed where supported/used;
- sample size (`n` repetitions or graded outputs), valid/invalid/excluded counts;
- source-run provenance and review status, including legacy/unknown warnings;
- sanitized errors/categories; never keys, authorization headers or provider response bodies.

Provider selection must be explicit. The registry supports Gemini (`--provider gemini`,
default live), OpenRouter (`--provider openrouter`), generic compatible endpoints
(`--provider openai`) and offline `--provider mock`; see
[provider configuration](provider-configuration.md). Switching from Gemini to OpenRouter changes
configuration only and never cross-sends credentials. For Gemini and OpenRouter, record the
exact model ID in the experiment config because different models are different experimental
conditions.

## 3. Deterministic and sampling controls

- **Temperature:** case advocate/judge calls use the configured client temperature, default
  `0.7` for live generation. Staged assignment reviews use temperature `0.0` to reduce review
  noise. CLI `persona` and `facts` graders default to `0.0`; `--temperature` overrides for a
  chosen run. Stability, order and ablation inherit the configured judge client temperature
  (default `0.7` when `--temperature` is omitted); pass an explicit `--temperature` to freeze a
  deliberate value. Because sampling is stochastic at temperature above 0, stability needs
  repeats and should not be interpreted from one observation.
- **Seed:** `order` records and uses an explicit `--seed` (default `0`) to derive each trial's
  shuffled advocate order deterministically. `run --seed` sets each repeated case's seed value.
  Other provider-side sampling is only reproducible to the extent the provider supports and
  honors seeds; the repository never claims it can force deterministic vendor sampling.
- **Sample size:** choose `n` before running and report it. Stability/order/ablation produce
  `3 * n` judge observations per prompt variant (one per judge per trial). Persona/facts produce
  one graded output per valid saved agent output: up to 7 per run (4 advocates + 3 judges), or 4
  with `--no-judges`. More repetitions reduce noise but cost calls.
- **Retries:** validation retries can add calls beyond minima. All attempts are recorded; a
  failed call that exhausts validation/provider retries is invalid and excluded from valid
  counts. Never hide or count invalid observations as verdicts.
- **Invalid handling:** `INVALID` outputs remain in raw observations for audit but are excluded
  from valid counts, rates, agreement and majority. A rate or agreement value requires at least
  two valid observations; otherwise it is recorded as unavailable (`null`), and ties/unavailable
  states are shown explicitly. No majority is declared without the required valid observations.

## 4. Experimental conditions

| Condition | Prompt/process | What varies | What stays fixed |
|---|---|---|---|
| `full` | Judge profile + three books + five-question block + charge sheet + all four arguments | Repeats, or order/seed | Same accepted arguments and judge slot |
| `no_questions` | Judge profile + books, five-question block removed | Prompt variant | Arguments, judge slot, model |
| `name_only` | Judge name/title/based-on identity only, profile content removed | Prompt variant | Arguments, judge slot, model |
| `bare` | Anonymous generic judge; model-visible prompt identical across all three judge slots | Prompt variant/system identity | Arguments, model, judge slot |
| `stability` | Repeated judge calls on same order/input | Trial repetitions | Arguments/order/model/temperature |
| `order` | Repeated judge calls with shuffled advocate order | Order (seed-derived) | Arguments/model/temperature |
| `persona` | Grader checks Must-admit / Must-not rubric items | Grader model/rubric | Saved outputs |
| `facts` | Grader classifies every factual/predictive claim | Grader model | Saved outputs; keyword scan automatic |

Ablation compares these four variants as research conditions on the same input. The `bare`
variant is deliberately prompt-anonymous across judge slots; it is a prompt control, not the
official tribunal configuration. No experiment mutates historical source runs except writing
new experiment files into the selected run's `experiments/` directory; use a temporary/separate
copy for paid exploratory work.

## 5. Call-count estimates before paid runs

Estimate paid calls **before** executing and keep provider-side budgets/alarms active. The
minima below ignore retries and validation failures, which can add calls up to the configured
retry cap:

| Command | Minimum calls | Formula/example |
|---|---|---|
| Case `run --repeat R` | `14 * R` | One full case: 7 drafts + 7 assignment reviews = 14. `R=2` → 28 minimum. |
| `stability -n N` | `3 * N` | Three judges per trial. `N=2` → 6. |
| `order -n N` | `3 * N` | Three judges per trial. `N=2` → 6. |
| `ablation -n N` | `12 * N` | 4 variants × 3 judges × N. `N=2` → 24. |
| `persona` over R saved runs | `7 * R` with judges; `4 * R` without | One grading call per valid output per rubric. |
| `facts` over R saved runs | `7 * R` with judges; `4 * R` without | One classification call per valid output. |

Each reviewer/grader call may itself need validation retries. Always multiply by a safety margin,
confirm the provider's current pricing separately (this repository makes no price/availability
claims), and start with a small authorized run. Offline mock equivalents make zero provider
calls and consume no credits.

Example controlled paid sequence (only after an operator configures/authorizes live policy;
shown for its structure, not executed in Turn 05):

```sh
# 1 case => 14 minimum calls
python -m tribunal run --provider gemini --model "<gemini-model-id>" --repeat 1 --out runs/live-check
RUN=$(ls -d runs/live-check/* | head -n 1)
# stability N=2 => 6 minimum calls
python -m tribunal stability --provider gemini --model "<gemini-model-id>" --run "$RUN" -n 2
# order N=2 seed 0 => 6 minimum calls
python -m tribunal order --provider gemini --model "<gemini-model-id>" --run "$RUN" -n 2 --seed 0
# ablation N=2 => 24 minimum calls
python -m tribunal ablation --provider gemini --model "<gemini-model-id>" --run "$RUN" -n 2
# evaluations over 1 saved run => 7 minimum calls each
python -m tribunal persona --provider gemini --grader-model "<independent-grader-id>" --runs "$RUN" --out runs/live-check/evals
python -m tribunal facts --provider gemini --grader-model "<independent-grader-id>" --runs "$RUN" --out runs/live-check/evals
```

For an OpenRouter equivalent, select `--provider openrouter` and configure
`OPENROUTER_API_KEY`/`OPENROUTER_MODEL`; never reuse Gemini credentials. Provider policy still
requires explicit live enablement, allow-list identity and `ALLOW_LIVE=1` for batch scripts.

## 6. Reporting and interpretation

Reports must state all of the following rather than a bare percentage:

1. Provider, exact model identity, role overrides, prompt variant/hashes and temperature/seed.
2. Number of planned trials, valid observations, invalid/excluded observations and source runs.
3. Per-judge verdict counts and rates only where valid observations ≥ 2; explicit unavailable
   or tie states otherwise.
4. Pairwise agreement and all-three agreement with their effective sample sizes; joint verdict
   patterns only for trials where all relevant judges were valid.
5. Synthetic/empirical/human-verification labels from the artifact.
6. Same-model warning when the grader model equals a generator model; a different grader model
   is preferred but still requires human calibration.
7. Limitations: small N, stochastic sampling, provider differences, reviewer/grader error,
   deterministic marker leads and unverified semantic support.

Never pool mock/synthetic observations with live observations, never merge the three judge
verdicts into one outcome, and never retroactively rewrite historical legacy artifacts. Legacy
runs without schema-v2 provenance must be labeled legacy/unreviewed.

## 7. Human-review methodology and worksheet

Human review is required to establish semantic support, persona fidelity and grader validity.
Do **not** fill labels by guessing or copy model output as human judgment. The existing
calibration helper (`tribunal/calibration.py`) provides blank templates and agreement math;
no human labels are recorded in this repository.

Suggested blinded procedure:

1. **Select a sample size before seeing outputs:** e.g., 10–20 claim citations and 10–20 persona
   rubric items per condition, stratified across advocates/judges and prompt variants. Record
   the sampling rule.
2. **Blind the reviewer:** hide model/provider identity and condition labels where feasible.
   Assign an independent reviewer not involved in generating the outputs.
3. **Rate independently against the asset pack:** for each claim/citation mark
   `supported`, `not_supported`, `uncertain` with a short reason; for each persona item mark
   satisfied/not satisfied using the literal Must-admit/Must-not/Limits text. Do not reward
   eloquence or a correct-sounding conclusion.
4. **Calibrate:** have a second reviewer label an overlapping subset; report raw agreement and
   disagreements. Resolve disagreements by referring to the pack text, not by majority vote on
   the case verdict.
5. **Compare with model graders:** report human–grader agreement and error examples. Do not claim
   grader accuracy or model quality without this evidence.
6. **Record provenance:** reviewer role (not personal secrets), date, sample counts, rubric
   version, any exclusions and limitations.

Worksheet template (copy into a review record; leave blank until real review occurs):

| Item ID | Source artifact/run | Agent/role | Claim or rubric item | Human label | Reason / fact cited | Reviewer | Date |
|---|---|---|---|---|---|---|---|
| H-001 |  |  |  | supported / not_supported / uncertain |  |  |  |
| H-002 |  |  |  | supported / not_supported / uncertain |  |  |  |

For persona items use `satisfied / not_satisfied` and quote the exact phrase from the output.
Store completed annotations separately from model outputs, report inter-rater agreement where
a second reviewer exists, and keep the original run artifacts unchanged.

## 8. Reproducible offline commands and verification boundary

```sh
TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/runs"
RUN=$(ls -d "$TMP"/runs/2* | sort | head -n 1)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal stability --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal order --provider mock --run "$RUN" -n 2 --seed 0
PYTHONDONTWRITEBYTECODE=1 python -m tribunal ablation --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal persona --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal facts --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
```

These offline commands make zero provider calls. Their reports are explicitly synthetic and
non-empirical. Real-provider behavior, model-quality differences, provider reliability,
temperature/seed stability, inter-rater agreement and semantic support remain unverified until
an authorized operator and independent human reviewers complete the work above.
