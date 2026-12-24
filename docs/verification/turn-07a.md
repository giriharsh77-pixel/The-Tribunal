# Turn 07A verification

Coding provenance: OpenCode, `opencode/mimo-v2.6-flash-free` ("MiMo-V2.6-Flash Free"),
replacing `openai/gpt-5.6-luna-fast` because of previous coding-model quota limitations.
Historical model attribution (GPT-6.2 Astra handoff, GPT-5.6 Luna Fast for Turns 06B/06C) is
preserved in [CONTEXT.md](../../CONTEXT.md) and [AUDIT_TRAIL.md](../../AUDIT_TRAIL.md).
No live provider call, credential read, `.env` read, commit, push, deployment or historical
`runs/` edit was performed.

## Failing-first evidence (genuine red runs)

New regressions were written before each fix and run against the pre-fix state.

1. `tests/test_turn06c_contract.py` before `ADMISSION_CONCESSIONS` existed:

```text
ImportError while importing test module '.../tests/test_turn06c_contract.py'.
E   ImportError: cannot import name 'ADMISSION_CONCESSIONS' from 'tribunal.profiles'
1 error in 0.16s
```

2. Admission-concession pairing with the prompt block reverted (pre-fix state reproduced):

```text
____ test_advocate_prompt_publishes_every_admission_id_with_its_concession ____
>               assert f"- {admission_id}: {concession}" in prompt, (key, admission_id)
E               AssertionError: ('jon', 'unarmed')
E               assert '- unarmed: Daenerys was unarmed when they met' in 'You are Jon Snow ...
1 failed, 5 passed in 0.11s
```

3. `tests/test_turn07a_routing.py` before `tribunal/routing.py` existed:

```text
E   ImportError: cannot import name 'routing' from 'tribunal' (.../tribunal/__init__.py)
1 error in 0.21s
```

4. Before the reviewer client was built through the participant factory (routing bug):

```text
____ test_reviewer_configuration_stays_out_of_the_participant_assignment ____
>       assert calls[-2]["participant"] == REVIEWER_SLOT
E       AssertionError: assert 'arendt' == 'reviewer'
```

5. Before the CLI flags existed (partial `multi_llm` configuration reached argparse):

```text
tribunal: error: unrecognized arguments: --execution-version multi_llm --model-kant mock:kant-only
E       SystemExit: 2
```

No assertion was weakened to reach green; two early test-helper expectations (call recording
timing, a dict-in-`assert` idiom) were corrected for accuracy during implementation without
relaxing the behavior under test.

## Final offline results

- `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`
  — **191 passed in 56.20s**, **191 passed in 56.26s** after the documentation updates, and
  **191 passed in 56.00s** in the final run (baseline before this turn: **167 passed in 53.70s**).
- Targeted: `tests/test_turn07a_routing.py` — **21 passed**;
  `tests/test_turn06c_contract.py` — **6 passed**; both together — **26 passed**.
- `python -m ruff check --select E9,F63,F7,F82 tribunal tests streamlit_app.py`
  — **All checks passed!**
- `python -m compileall -q tribunal streamlit_app.py` — passed.
- `git diff --check` — clean.

## Mock CLI smoke (temporary directory, explicit `--provider mock`)

```sh
python -m tribunal run --provider mock --execution-version single_llm \
  --model mock:smoke-single --out "$SMOKE/single"
python -m tribunal run --provider mock --execution-version multi_llm \
  --reviewer-model mock:smoke-reviewer --model-jon mock:smoke-jon \
  --model-tyrion mock:smoke-tyrion --model-daenerys mock:smoke-daenerys \
  --model-grey_worm mock:smoke-greyworm --model-kant mock:smoke-kant \
  --model-mill mock:smoke-mill --model-arendt mock:smoke-arendt --out "$SMOKE/multi"
```

Both exited 0 and produced one run directory each with separate verdicts
(NOT JUSTIFIED / JUSTIFIED / NOT JUSTIFIED). On the `multi_llm` run:

- `model_routing.execution_version = multi_llm`, `distinct_participant_models = 7`,
  `reviewer_model = mock:smoke-reviewer`, `identity_violations = []`.
- `call_log.jsonl` requested models by stage: advocates
  `mock:smoke-jon`, `mock:smoke-tyrion`, `mock:smoke-daenerys`, `mock:smoke-greyworm`;
  judges `mock:smoke-kant`, `mock:smoke-mill`, `mock:smoke-arendt`;
  `pack_review` `mock:smoke-reviewer`.
- `report.md` contains `## Model routing (participant model assignment only)` with all seven
  assignments and `Responding-model identity checks: 14 call(s), 0 unexpected`.
- `prompt_hashes` of the `single_llm` and `multi_llm` runs are **equal**, and both record
  `prompt_version: turn-07a-v1` — identical prompts across versions.

Downstream commands on the routed run all exited 0:
`tribunal stability|order|ablation --provider mock --run <run> -n 2`, and
`tribunal persona|facts --provider mock --runs <single> <multi> --out <evals>`.
The single-run case has no `model_routing` key and keeps `schema_version: 2`.

## Negative CLI check

```sh
python -m tribunal run --provider mock --execution-version multi_llm \
  --model-kant mock:kant-only --out "$NEG"
```

Output:

```text
error: multi_llm is missing participant assignment(s): arendt, daenerys, grey_worm, jon, mill, tyrion.
EXIT=1
NO OUTPUT DIR
```

The assignment is validated before the run directory is reserved, so a rejected configuration
leaves no partial output behind.

## Historical and security integrity

- `find runs -newermt '2026-12-24' -type f` → **0 files**; `git ls-files runs` → **0 tracked
  files**. No historical artifact was modified.
- `git status --porcelain` shows only the expected Turn 07A files:
  `tests/test_turn06c_contract.py`, `tribunal/audit.py`, `tribunal/cli.py`,
  `tribunal/pipeline.py`, `tribunal/profiles.py`, `tribunal/prompts.py`,
  `tribunal/provenance.py`, `tribunal/report.py` (modified) plus
  `tests/test_turn07a_routing.py` and `tribunal/routing.py` (new).
- No `.env` was opened; no API key, token or provider response body appears in any changed
  file. Test credentials are obvious fake strings (`test-key-not-a-real-secret`).

## Remaining limitations

Live provider behavior, real cross-vendor responding-model identity, per-participant
credential provisioning, billing/quota behavior, Streamlit UI selection of the two versions,
cross-version research comparison and formal accessibility review were not exercised in this
turn. Deterministic identity checks cannot prove semantic independence between models, and
`unreported` identity (mock/curated clients) is not evidence of a match.
