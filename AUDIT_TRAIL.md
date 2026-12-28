# Tribunal audit trail

## Turn 10K review provenance

2026-12-28 · Standard academic artifacts now explicitly report structural validation with
semantic review not performed and no semantic approval. User-supplied evidence records a
successful seven-participant Version 2 execution (11 requests, no auxiliary reviews), using
turn-10e-v1 but containing contradictory legacy review metadata; historical artifacts remain
unchanged.

## Turn 10J structured judicial citations

2026-12-28 · The reported live Version 2 audit had four advocates plus Kant and Arendt
successful, while Mill exhausted structural retries after inline/missing judicial citations.
Offline corrections require per-object fact arrays, exact JSON paths in validation feedback, and
retry-aware isolation analysis that uses canonical first attempts. No live rerun or historical
artifact modification was performed.

## Turn 10I three-judge hybrid

2026-12-28 · Extended the disabled-by-default hybrid allowlist to three paid judges with
participant-specific models and reference prices, retaining the shared $0.50 process-local
reservation and six-call trial ceiling. Free advocates and Version 1 remain unchanged. No live
requests or historical-run edits were made.

## Turn 10H controlled hybrid

2026-12-28 · Added a disabled-by-default server-only hybrid policy allowing only Version 2 Kant
to use `openai/gpt-4.1-mini`. Version 1 remains free-only; paid requests are capped at two,
4,096 output tokens, 16,000 estimated input tokens and $0.50 conservative process-wide
reservation. Durable cross-session/replica accounting is unavailable. Verification is mocked
only; no paid request was made.

## Turn 10G bounded provider recovery

2026-12-28 · Offline implementation addresses genuine deployed Version 2 evidence: Flint
finished at length with zero usable content at 8,192 tokens, and Gemma returned HTTP 429
without `Retry-After`. Public recovery is bounded to one retry per participant, uses the
shared reservation/backoff/deadline path, and never retries configuration or policy failures.
Model-specific token ceilings are validated and recorded. No live replay or historical-run edit
was performed.

## Turn 10F model compatibility

2026-12-28 · Added server-controlled per-model omission of the optional public-lane reasoning
parameter. Flint is omitted by default; additional fixed free model IDs may be listed with
`TRIBUNAL_PUBLIC_OMIT_REASONING_MODELS`. Version 1's global reasoning setting is otherwise
unchanged. The original Version 2 HTTP 400/429 observations remain unconfirmed diagnostics;
no live replay was performed.

## Turn 10E.1 recovery

2026-12-28 · OpenCode `openai/gpt-5.6-luna` recovered the interrupted Turn 10E.1 work from
checkpoint `dfe9f4a`. The existing judge ID validation was preserved; normalization now occurs
before enhanced review and preserves raw provider attempts. Offline tests cover all three
judge mappings and ablation isolation. No live calls, credentials, commits, pushes, deployment
or historical `runs/` edits occurred. See [development log](docs/development/turn-10e1.md) and
[verification](docs/verification/turn-10e1.md).

## Turn 07A final audit · 24 December 2026

OpenCode used `opencode/mimo-v2.6-flash-free` ("MiMo-V2.6-Flash Free"), replacing
`openai/gpt-5.6-luna-fast` because of previous coding-model quota limitations; Turns 05B/05C
(GPT-6.2 Astra) and 06B/06C (GPT-5.6 Luna Fast) attribution is preserved in
[CONTEXT.md](CONTEXT.md). Turn 07A implements dual-version execution (`single_llm` /
`multi_llm`) behind one pipeline through the shared model-assignment contract in
[tribunal/routing.py](tribunal/routing.py) and out-of-band role-based routing, plus closure of
the Turn 06C admission-concession blocker (`profiles.ADMISSION_CONCESSIONS`, prompt contract
block, `PROMPT_VERSION = "turn-07a-v1"`).

Failing-first red runs were recorded before each fix: an `ImportError` for
`ADMISSION_CONCESSIONS`, an assertion failure `AssertionError: ('jon', 'unarmed')` against the
pre-fix prompt, an `ImportError` for `tribunal.routing`, `assert 'arendt' == 'reviewer'` for
the reviewer lane, and argparse `SystemExit: 2` before the CLI flags existed. Final offline
suite: **191 passed in 56.00s** (baseline 167 passed in 53.70s); critical Ruff and
`compileall` passed; mock CLI smoke passed for both versions with equal prompt hashes and
separate verdicts; stability/order/ablation and persona/fact evaluations passed on the routed
run. `git diff --check` is clean; `git status` shows only the expected Turn 07A files; no file
under `runs/` was modified (0 files newer than the session date, 0 tracked). No live call,
`.env`/credential read, commit, push or deployment occurred. Details:
[development log](docs/development/turn-07.md) ·
[verification](docs/verification/turn-07a.md).

## Turn 06B model provenance

Turn 06B used OpenCode with `openai/gpt-5.6-luna-fast`, a model switch due to previous
coding-model quota limitations. No live calls, secrets, historical-run edits, commit, push or
deployment were used.

Final Turn 06B evidence: offline pytest **164 passed in 58.79s**; mock CLI batch with two
shuffled repetitions passed and retained separate Judge A/B/C verdicts. Streamlit AppTest and
isolation checks passed within the suite. Remaining limitations are semantic/human review,
live-provider behavior and formal accessibility review.

## Turn 06C final audit

OpenCode used `openai/gpt-5.6-luna-fast`, switched because of previous coding-model quota
limitations. The shared admission-ID contract is implemented and covered for all four advocates;
the official hyperlink relationships are represented; variant-aware prompt behavior, synthetic
experiment labeling and strict malformed-output handling were verified offline. The final suite
reported **167 passed in 72.86s**. No live calls, secrets, commits, pushes, deployments or
historical-run edits occurred. See [Turn 06C verification](docs/verification/turn-06c.md).

## Final academic submission preparation

Feature development is frozen. Documentation-only submission preparation updated `README.md`,
added `SUBMISSION.md`, and expanded `.gitignore` for common virtual-environment directories.
No application logic, historical run, secret, provider configuration or deployment was changed.
The professor-facing documents accurately state the offline evidence and unresolved external
requirements: no live execution, no human semantic verification, no approved recorded fixture,
no formal accessibility audit and no final release hash comparison. The deployed application and
GitHub URLs were recorded as user-provided submission links, not independently tested in this
offline session.

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md)


## Baseline review

2026-12-21 · Codex reviewed the working folder, created the three linked documents and ran offline verification. No commit was available to establish historical authorship. Use the [file inventory](docs/artifact_inventory.md) to identify the exact source and saved evidence reviewed.

### TRB-01

[Case and evidence](SPECIFICATION.md#trb-01-case-and-evidence) · [Case inputs](CONTEXT.md#case-inputs) · [facts](tribunal/facts.py)

Inspect the rendered charge sheet and saved claims. The grader flags possible violations for review. [Evidence](runs/gemini-full/evals/fact_discipline.md)

### TRB-02

[Independent advocates](SPECIFICATION.md#trb-02-independent-advocates) · [Case inputs](CONTEXT.md#case-inputs) · [prompts](tribunal/prompts.py)

Four role records pass the structural validator. Content fidelity is assessed separately. [Evidence](AUDIT_TRAIL.md#saved-case-trace)

### TRB-03

[Independent judges](SPECIFICATION.md#trb-03-independent-judges) · [Case inputs](CONTEXT.md#case-inputs) · [pipeline](tribunal/pipeline.py)

Inspect judge inputs in the prompt builder. Compare all three saved rulings with the rendered table. [Evidence](AUDIT_TRAIL.md#saved-case-trace)

### TRB-04

[Validation and retries](SPECIFICATION.md#trb-04-validation-and-retries) · [Execution](CONTEXT.md#execution-and-configuration) · [validate](tribunal/validate.py)

Mock tests cover recovery, exhaustion, validators and advocate failure. Invalid-judge display inspected in report.py. [Evidence](AUDIT_TRAIL.md#offline-verification)

### TRB-05

[Provider configuration](SPECIFICATION.md#trb-05-provider-configuration) · [Configuration](CONTEXT.md#execution-and-configuration) · [llm](tribunal/llm.py)

Mock exercised through the CLI. HTTP request construction inspected. Live transport unverified in this review. [Evidence](AUDIT_TRAIL.md#offline-verification)

### TRB-06

[Run and persistence](SPECIFICATION.md#trb-06-run-and-persistence) · [Execution](CONTEXT.md#execution-and-configuration) · [cli](tribunal/cli.py)

Two fresh shuffled mock runs completed. Historical reports and individual records reconciled. [Evidence](AUDIT_TRAIL.md#saved-case-trace)

### TRB-07

[Stability](SPECIFICATION.md#trb-07-stability) · [Experiments](CONTEXT.md#experiments-and-evaluations) · [experiments](tribunal/experiments.py)

Mock command completed and saved summary inspected. [Evidence](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/experiments/stability.json)

### TRB-08

[Order effect](SPECIFICATION.md#trb-08-order-effect) · [Experiments](CONTEXT.md#experiments-and-evaluations) · [experiments](tribunal/experiments.py)

Mock command completed. Historical trial rows retain the orders shown. [Evidence](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/experiments/order_effect.json)

### TRB-09

[Prompt ablation](SPECIFICATION.md#trb-09-prompt-ablation) · [Experiments](CONTEXT.md#experiments-and-evaluations) · [experiments](tribunal/experiments.py)

Mock command and bare-prompt test passed. Bare prompt still includes a judge-specific role marker. [Evidence](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/experiments/ablation.json)

### TRB-10

[Persona fidelity](SPECIFICATION.md#trb-10-persona-fidelity) · [Experiments](CONTEXT.md#experiments-and-evaluations) · [evals](tribunal/evals.py)

Mock evaluation completed. Historical grader assessments available. Human agreement unverified. [Evidence](runs/gemini-full/evals/persona_fidelity.json)

### TRB-11

[Fact discipline](SPECIFICATION.md#trb-11-fact-discipline) · [Experiments](CONTEXT.md#experiments-and-evaluations) · [evals](tribunal/evals.py)

Mock evaluation completed. Historical grader flags include unsupported certainty in alternative outcomes. Human agreement unverified. [Evidence](runs/gemini-full/evals/fact_discipline.json)

## Saved case trace

The [terminal transcript](output-gemini-helium.txt) records the Gemini batch. For its first case the saved seed was 0. The [prompts](tribunal/prompts.py) builder combines the [case record](tribunal/facts.py) and [role profiles](tribunal/profiles.py). The aggregate records the advocate order as Daenerys, Jon, Tyrion, Grey Worm. The following are the actual role records in that order, followed by the rulings.

| Agent | Validated work product | Attempts |
|---|---|---|
| [Daenerys Targaryen](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/advocates/daenerys.json) | Prosecution | 1 |
| [Jon Snow](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/advocates/jon.json) | Defense | 1 |
| [Tyrion Lannister](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/advocates/tyrion.json) | Defense | 1 |
| [Grey Worm](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/advocates/grey_worm.json) | Prosecution | 1 |
| [Judge A - Duty and Right](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/judges/kant.json) | NOT JUSTIFIED | 1 |
| [Judge B - Harm and Liberty](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/judges/mill.json) | JUSTIFIED | 1 |
| [Judge C - Power and Responsibility](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/judges/arendt.json) | JUSTIFIED | 1 |

Each individual file equals its entry in the [aggregate](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/results.json). Parsing the final raw attempt yields the stored output, and each output passes the current role validator. Rendering the aggregate reproduces the [saved report](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/report.md) exactly. Across all 13 historical cases these checks passed for 91 role records and 13 reports. The 91 records contain 94 attempts. These checks establish internal consistency; the records omit the original request payloads and source revision.

To repeat the historical reconciliation, run this from the project root. A failed assertion identifies the affected case or agent.

```sh
PYTHONDONTWRITEBYTECODE=1 python - <<'CHECK'
import json
from pathlib import Path
from tribunal.llm import extract_json
from tribunal.report import render_case_report
from tribunal.validate import validate_advocate, validate_judge

for case in sorted(Path("runs").rglob("results.json")):
    result = json.loads(case.read_bytes())
    for group in ("advocates", "judges"):
        for key, record in result[group].items():
            path = case.parent / group / (key + ".json")
            assert json.loads(path.read_bytes()) == record, path
            output = extract_json(record["attempts"][-1]["raw"])
            assert record["ok"] and output == record["output"], path
            errors, _ = validate_advocate(output) if group == "advocates" else validate_judge(output, key)
            assert not errors, (path, errors)
    assert render_case_report(result) == (case.parent / "report.md").read_text(), case
CHECK
```

## Offline verification

Executed from the project root on 2026-12-21. The initial pytest invocation stopped before collection because an installed third-party plugin tried to bind a local socket. With external plugin autoload disabled, all 11 project tests passed. See [test cases](tests/test_pipeline.py).

```sh
env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python -m pytest -p no:cacheprovider -q tests/
AUDIT_OUT=$(mktemp -d)
env PYTHONDONTWRITEBYTECODE=1 OUT="$AUDIT_OUT" EXTRA="--provider mock" N_RUNS=2 REPS=2 ABL=2 ./scripts/run_all.sh > "$AUDIT_OUT/verification.log"
```

The batch exited 0 after run, stability, order, ablation, persona and facts. It wrote two case reports, three experiment report pairs for the first run and two evaluation report pairs. This exercises command routing, validation and persistence offline. Live endpoint behavior and the substantive quality of judgments remain unverified by these tests.

## Adding an audit entry

Append a dated entry for each change. Record the actor, requirement link, context link, affected code or prompt, and resulting work product. Identify the commit or content hash, reproduction command, observed result and remaining gaps. For a model run, link the individual attempts, aggregate and rendered report. Retain earlier entries so a later verification can be compared with this baseline.

## Asset pack conformance review

2026-12-21 · Codex reread the [Word asset pack](The%20Tribunal_%20the%20Jon%20Snow%20case%20asset%20pack.docx) and checked [TRB-01 through TRB-03](SPECIFICATION.md#trb-01-case-and-evidence) against the [case inputs](CONTEXT.md#case-inputs), runtime and saved outputs. The default pipeline implements the prescribed procedure. Some accepted arguments breach the evidence rules.

| Pack requirement | Verification and finding |
|---|---|
| Asset 01 and evidence boundaries | Extracted the Word text and compared the eight facts, six open questions, five evidence rules, exclusions, case question, event and judge note with [facts.py](tribunal/facts.py), ignoring punctuation, case and spacing. All checked passages matched. |
| Assets 02–08 | Compared all four advocate profiles and each judge’s focus, three book titles and summaries, five questions, priorities and limits against the extracted text. All checked values matched. The full [prompt builders](tribunal/prompts.py) supply the relevant profile and common evidence rules. |
| Sequence and independent decisions | The [pipeline](tribunal/pipeline.py) gives each advocate the shared charge sheet, then gives each judge that sheet and all four arguments in the same order. No judge receives another ruling. The [case report](tribunal/report.py) preserves the three verdicts individually. |
| Required output | Reran the [validators](tribunal/validate.py) on 52 advocate and 39 judge outputs from all 13 saved cases. All passed. This checks fields, allowed verdicts, fact IDs, argument counts and closing length. A valid ID alone cannot establish that the cited fact supports the claim. One case uses mock placeholders. |
| Predictions and alternative actions | Jon’s second point in the [first full-run argument](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/advocates/jon.json) says the armies and dragon “would have answered any challenge with force.” Their response to an untried arrest is a prediction. The answer labels a different prediction in the next sentence. Across five Gemini cases, the [fact grader](runs/gemini-full/evals/fact_discipline.json) classified 47 of 504 claims as unlabeled guesses, one as invented and two as hindsight. These are model assessments. |
| Judicial limits | The [persona grader](runs/gemini-full/evals/persona_fidelity.json) credited Judge C with identifying concrete failures of judgment or responsibility in two of five cases. The other three are flagged for human review. |
| Additional project features | Stability, order, ablation and grading are research extensions. The ablation command deliberately removes the judge questions or profile in its control conditions. Those outputs should be interpreted as experimental comparisons. The pack specifies the full-profile procedure. |

Rechecked the existing test suite with the offline pytest command above. All 11 tests passed. The review did not independently adjudicate every claim against the TV series. No runtime or saved output was changed.

## Asset pack review before publication

2026-12-21 · Codex implemented the follow-up to the [conformance review](#asset-pack-conformance-review). The [validation requirement](SPECIFICATION.md#trb-04-validation-and-retries) and [execution context](CONTEXT.md#execution-and-configuration) describe the new normal case path. The original inventory and conformance findings above refer to the pre-change baseline.

- **Work.** The [review prompt](tribunal/prompts.py) checks each draft against its actual role instructions, charge sheet and required output. The [pipeline](tribunal/pipeline.py) saves the reviewer’s raw response and categorized findings under the corresponding draft attempt, returns findings to the author, and withholds a completed case on exhausted review. The [CLI](tribunal/cli.py) reserves a fresh case directory. The [mock provider](tribunal/llm.py) simulates successful review.
- **Regression evidence.** The [tests](tests/test_pipeline.py) use a scripted review to reject an unlabeled prediction, accept its revision, reject a judge’s missing role obligation, and fail closed on an incomplete reviewer response. The offline pytest command above passed all 14 tests. A temporary mock batch using the same command as above with N_RUNS=2, REPS=1 and ABL=1 completed all six commands. Both aggregate files contained successful nested review records for all seven roles.
- **Verification boundary.** Historical Gemini runs retain their original outputs. Fresh testing establishes correction, rejection and persistence behavior offline. Detection accuracy on new live model outputs remains unmeasured. The prompt-variant experiments continue to measure direct judge responses.

## Streamlit provider selection

2026-12-21 · Codex implemented [TRB-12](SPECIFICATION.md#trb-12-web-execution) in the [web interface](CONTEXT.md#web-interface). Streamlit AppTest with injected client responses verified that launch makes no model call, the primary button requests the live provider, a live error reveals the manual fallback, and selecting fallback labels the output as simulated. A session rerun made no additional call. The existing 14 tests passed. Verification used local app execution and did not contact a model endpoint or publish a cloud deployment.

## Build Turn 02 — correctness and context engineering

2026-12-22 · OpenCode implemented the Turn 02 fixes against [TRB-01–TRB-12](SPECIFICATION.md) and the proposed TRB-13–TRB-24 roadmap. Full commands and observed outputs are in [Turn 02 verification](docs/verification/turn-02.md); decisions and remaining work are in the [development log](docs/development/turn-02.md) and [requirements traceability](docs/requirements-traceability.md). No live provider calls, no `.env` reads and no commits or pushes were made; the working tree is uncommitted against base commit `98d1129` on branch `main`.

- **Requirements and work products.** Corrected valid-only experimental metrics, explicit ties/unavailable states and minimum valid sample sizes ([experiments.py](tribunal/experiments.py), [report.py](tribunal/report.py)); removed model-visible routing markers, moved mock routing out of band and added identical identity-free `bare` judge prompts plus `name_only` variant ([prompts.py](tribunal/prompts.py), [llm.py](tribunal/llm.py)); persisted sanitized partial attempt/review records on provider failure and validation exhaustion while keeping review gates fail-closed ([pipeline.py](tribunal/pipeline.py), [llm.py](tribunal/llm.py), [evals.py](tribunal/evals.py), [provenance.py](tribunal/provenance.py)); restored the exercise-leader exception and strengthened evidence precedence, labels, Arendt guidance and deterministic validation/warnings ([facts.py](tribunal/facts.py), [prompts.py](tribunal/prompts.py), [validate.py](tribunal/validate.py)); added schema-v2 provenance, same-model evaluation warnings and legacy outcome labeling ([provenance.py](tribunal/provenance.py), [evals.py](tribunal/evals.py), [report.py](tribunal/report.py)); restructured context docs (`AGENTS.md`, `CLAUDE.md`, `CONTEXT.md`, `docs/artifact_inventory.md`, `SPECIFICATION.md`, `docs/requirements-traceability.md`, `README.md`).
- **Regression evidence.** Added `tests/test_turn02_regressions.py` (25 functions, 30 collected cases) and made only clean-prompt/variant hook updates in `tests/test_pipeline.py`. Failing-first red run on the pre-fix code: `29 failed, 15 passed in 0.65s` (`/tmp/turn02_red.log`). Final offline command `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`: `44 passed in 0.39s` (rerun after doc updates: `44 passed in 0.62s`).
- **Smoke and historical integrity.** Offline mock CLI run/stability/order/ablation/persona/facts sequence exited 0 in a temporary directory; `OUT=<tmp> N_RUNS=2 REPS=1 ABL=1 EXTRA="--provider mock" ./scripts/run_all.sh` exited 0 with all six steps. All 137 historical files under `runs/` matched their pre-edit SHA-256 snapshot (`sha256sum -c` exit 0).
- **Verification boundary.** Live model compliance, provider behavior, UI rerun and semantic review accuracy remain unverified offline; no human-labeled grader calibration exists; historical Gemini eval/ablation artifacts remain legacy/unreviewed; proposed TRB-13–TRB-24 work (exact context capture, call logging, runtime isolation attestations, interactive courtroom, dashboard, public deployment safeguards, commit/model pinning, audit bundle, accessibility) is not complete.
- **Content hashes.** SHA-256 of changed/new tracked documentation, source, and test files (excluding this audit file itself):

```text
60ad76b6dd6ec2ab35d229a6c8cd771125ba38897d747ce47c9380cb17b7349b  AGENTS.md
22061e318474e3d3fa8de891384434a3abea4dc5d74e439697d26b14eb7e1867  CLAUDE.md
954d6c21cc350a6bac069aa8059b869f7b97c6079538712db12e76d70a6be9a3  CONTEXT.md
71922cbe9c3b84ee8a9ac15a056b4fd73e55cd006fd1f15bca1bd0ebfe548f73  SPECIFICATION.md
c62d13edefc06112cea1b002f62b95a612d69c7e790152f3d1ae56994ef60199  README.md
abefb6df63e559414a03b0137887c32543d243dff078fb490e3f139027b03adc  docs/artifact_inventory.md
125e3a8f4b414365b51fdeca8072015a29d0a3303037d89d1944a894943b48d6  docs/requirements-traceability.md
938c11d74b6aa20cbb05bd9399c2a0bff6c2c17b5f44f8f329241930cd4a17db  docs/development/turn-02.md
e66f857e5be4bf7c143050211ce95527390bad01d5be1ea2105d2a5cb3651ecc  docs/verification/turn-02.md
454230b4edaa9c4e5c9528636a727647d9b8fa836244fbe1fba2b49913a08ab2  tests/test_pipeline.py
0442985fdd8b2d1d451389f80933e3d65d5f2b05214b038457e9985a3f1b9bbe  tests/test_turn02_regressions.py
5f33a7a45248201fdb534243957ff00427b851fb7ce58703c4dd762c0e302354  tribunal/facts.py
36f1567b88f630762918a0a4afaf479156f13312f1e85a5c76f6025a0c85e3a8  tribunal/llm.py
9e2d16beb2b34fee039debc442e0bc2a71b389f2aae6fb98d77ba91760177613  tribunal/pipeline.py
0e29d7816fbb6eb0b434b414c01ef263be2eef50faefea8b540ba7cb68dd915b  tribunal/prompts.py
d6ecbd846e525d70925f4ac9652d1f1867ca5194169308a3341a3762ef749908  tribunal/validate.py
17c0cac32d50facfa6cf1646561c82fc2af6a5e4584ce9061e7c3d29419cf43e  tribunal/provenance.py
693911f4cbf7bcbd93a598e57b21e0481cdcfa7844e24918be625d0082339dcf  tribunal/experiments.py
a4de1547c88665e205ffcb46093818aadae9a06b5f2f15bbac81f69478d34f02  tribunal/evals.py
394ee0079f061f4c8e0085b48af917f2e583539c3aeefdf96fc23fc66d9ae7e1  tribunal/report.py
```

## Build Turn 03 — runtime auditability

2026-12-22 · OpenCode implemented Turn 03 runtime auditability against TRB-13–TRB-17, TRB-22 and
TRB-23. Full commands, observed outputs and limitations are in [Turn 03 verification](docs/verification/turn-03.md);
artifact schemas and execution flow are in [runtime audit reference](docs/runtime-audit.md);
decisions and remaining work are in [development log](docs/development/turn-03.md) and
[requirements traceability](docs/requirements-traceability.md). Changes are uncommitted against
base commit `afb91b3`; no commits or pushes were made.

- **Work products.** Added execution-scoped `TrialAudit` with unique trial/call IDs, incremental
  sanitized context capture at the invocation boundary, append-only call lifecycle/retry/review
  log, live request-hash verification and provider-reported usage capture ([audit.py](tribunal/audit.py),
  [llm.py](tribunal/llm.py), [pipeline.py](tribunal/pipeline.py)); deterministic context-isolation
  checks ISO-01–ISO-09, F1–F8 evidence trace with reverse claim lookup and label analysis, runtime
  metrics and optional explicit-price cost ([audit_analysis.py](tribunal/audit_analysis.py));
  manifest checksums/integrity verification and symlink-safe ZIP export for completed/failed runs
  ([audit_bundle.py](tribunal/audit_bundle.py)); human calibration templates with blank human
  fields and unavailable-until-labeled agreement metrics ([calibration.py](tribunal/calibration.py));
  Streamlit session-state audit bundle preservation ([streamlit_app.py](streamlit_app.py));
  optional runtime progress events; and documentation updates.
- **Failing-first and final regression evidence.** Added `tests/test_turn03_runtime_audit.py`
  (15 functions) and `tests/test_turn03_isolation_evidence.py` (6 functions). Red baseline:
  isolation module failed collection with `ModuleNotFoundError: No module named 'tribunal.audit'`;
  runtime module `14 failed, 1 passed in 1.48s` (`/tmp/turn03_red.log` and
  `/tmp/turn03_red_runtime.log`). Final offline suite: `65 passed in 12.03s` with
  `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`. Three fixture/order
  mistakes in the new tests were corrected during implementation without weakening requirements,
  as documented in verification.
- **Smoke and integrity.** Offline mock CLI run/stability/order/ablation/persona/facts sequence
  and `OUT=<tmp> N_RUNS=2 REPS=2 ABL=2 EXTRA="--provider mock" ./scripts/run_all.sh` both exited
  0 in temporary directories; completed runs wrote the complete audit bundle and failed-run tests
  verified partial artifacts without `results.json`/`report.md`. All 137 historical `runs/` files
  matched their pre-edit SHA-256 snapshots (`sha256sum -c` exit 0). Streamlit AppTest passed with
  the audit bundle persisted in session state.
- **Verification boundary and incident.** Offline deterministic checks cannot establish semantic
  support, internal model independence, review accuracy or live provider behavior; no human
  calibration labels exist. One batch smoke command accidentally omitted
  `EXTRA="--provider mock"`, invoked the locally configured provider, and produced temporary
  outputs outside the project; it was terminated, its temporary directory was deleted and its
  outputs were not used as evidence. No credentials were printed or persisted in project
  artifacts. All reported smoke evidence comes from the subsequent explicitly mock-only run.
- **Content hashes (source/tests).**

```text
941fdfc19a1bf9ccc19594a1b9e2ffdf813b71545587475997e6d9941d456e41  streamlit_app.py
6165dc02e9ef39d2ff6644720812e5f9932f36fe7971bc76b5ff741a67ac2e7a  tribunal/audit.py
18766f8d0cafaa5e8e125cc6886e3f0ba0878590bc5c9c4b01557670b38ce7a7  tribunal/audit_analysis.py
29eea75edbf5cc5862fb7b967fb3ec830b5f689a8a0fd0525f79032aee2afa6b  tribunal/audit_bundle.py
0f68c80c582ab7cce230f3f4832cec05d793de9c6331ab9b3515065ec9e6002a  tribunal/calibration.py
a07d822a797ff0ed5a299640a3af6d880923d0aef9095a3ec4d8b50d556f74ae  tribunal/llm.py
f2bdf7cdc8c28df752725abfd91df6c16324edf19c479c4456302bf404ea73d2  tribunal/pipeline.py
4b60b0e3b35f362fd243a3d0b679744fd05e09335017223f288c6bcb1d98fb34  tests/test_turn03_runtime_audit.py
3b3a7406f572f851d593f25dfaec711c0dd1d377886218f40838a88e33835a72  tests/test_turn03_isolation_evidence.py
```

## Build Turn 04 — Premium Interactive Tribunal

2026-12-22 · OpenCode implemented Turn 04 against the interactive courtroom/research roadmap
([TRB-12](SPECIFICATION.md#trb-12-web-execution) update and TRB-18–TRB-24). Full commands,
observed results, browser checks and limitations are in [Turn 04 verification](docs/verification/turn-04.md);
decisions and file responsibilities are in [development log](docs/development/turn-04.md) and
[requirements traceability](docs/requirements-traceability.md). Changes are uncommitted against
base commit `d5a884c`; no commit, push, deployment or live provider call was made, and no
`.env` contents were read.

- **Work products.** Added bounded execution safeguards (`safeguards.py`, call budget and
  limit enforcement in `pipeline.py`/`audit.py`, explicit-provider and `ALLOW_LIVE=1` batch
  guard in `scripts/run_all.sh`); modular six-section Streamlit UI (`tribunal/ui/theme.py`,
  `components.py`, `state.py`, `sidebar.py`, `dossier.py`, `courtroom.py`, `arguments.py`,
  `chamber.py`, `research.py`, `audit_inspector.py`); thin coordinator and safe pending
  navigation (`streamlit_app.py`); pinned `plotly==6.5.0` alongside `streamlit==1.64.0`
  (`requirements.txt`); dark theme config (`.streamlit/config.toml`, with `secrets.toml`
  remaining ignored); and documentation updates (`README.md`, `CONTEXT.md`, `SPECIFICATION.md`,
  `docs/requirements-traceability.md`, `docs/development/turn-04.md`,
  `docs/verification/turn-04.md`).
- **Failing-first and final regression evidence.** Added `tests/test_turn04_safeguards_ui.py`
  (8 functions) and `tests/test_turn04_app.py` (22 tests via parametrization). Red baseline:
  safeguards module failed collection with `ModuleNotFoundError: No module named
  'tribunal.safeguards'` (`/tmp/turn04_red.log`); app suite `15 failed in 4.48s`
  (`/tmp/turn04_red_app.log`). Final offline suite:
  `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider` →
  `95 passed in 16.04s`. Two new-test fixture expectations were corrected for accuracy during
  implementation (performance summary has no `reviewed` field; context prompt test selects Jon's
  recorded call) without weakening requirements.
- **Smoke, guards and historical integrity.** In a fresh temporary directory with explicit
  `--provider mock`, the CLI run/stability/order/ablation/persona/facts sequence and
  `OUT=<tmp> N_RUNS=2 REPS=2 ABL=2 EXTRA="--provider mock" ./scripts/run_all.sh` exited 0 and
  wrote complete audit bundles; manifest/metrics recorded the 14-call minimum, limits and
  `model_calls_reserved: 14`. The batch script exited 2 before Python when `EXTRA` omitted a
  provider, and exited 2 without `ALLOW_LIVE=1` for `EXTRA="--provider openai"` (no output
  directory created). All 137 historical `runs/` files matched their pre-edit SHA-256 snapshots
  before and after smoke/UI checks (`shasum -a 256 -c` exit 0 for both snapshots).
- **Browser verification.** Headless Playwright/Chromium against the local mock-only app at
  desktop 1440×1250 and mobile 390×844: all six sections opened, explicit offline mock
  demonstration executed, arguments evidence toggle and audit tabs/downloads exercised, no
  horizontal overflow and no page errors in any checked state, theme/font/tooltip/progress
  styles measured. Artifacts were written under `/tmp/turn04-visual2/` only. Live provider
  execution remains unverified; no live button was selected.
- **Verification boundary.** Offline deterministic checks, mock AppTests and scripted viewport
  checks cannot establish live provider behavior, semantic truth, internal model independence,
  grader accuracy or full WCAG conformance. No auth, per-user rate/cost caps, manual per-draft
  approval editor or cloud secret-store verification exists; reports retain same-model and
  human-review warnings.
- **Content hashes (changed/new files excluding this audit file).**

```text
adaa120b82c0d22c8e28c65338ff806f9aad7f5ebce286a25c1b14e8a2a04976  requirements.txt
734b945dacb51f8dea06d20cc7a11fba715b7eb63292989eca5661c288e79eaf  scripts/run_all.sh
e4e772b1d2a17678be31fff9bf5c65978a4a93507000c47524941b74e6d88729  streamlit_app.py
674f6321e83f6390f70d2475ccf361968b6fda78ffaa2ecf413db2d5708778e1  .streamlit/config.toml
82273accc1ddcd0bb7c1d7e2dcc2069d524a29df918cea79ae6687dfe838b161  tribunal/safeguards.py
52817cc9fe782575be9bb8c15e3a55f7418c48c01d7a810910d81645ba3a050c  tribunal/audit.py
6635008aa70c4aa7de29be9f52ab921c184a4fa382122128ddf2121306a0e48a  tribunal/pipeline.py
44a6a1cb64a30a362d4263c6a7da991b73115ea4f9318d8fd2684c1c7419cd3b  tribunal/ui/__init__.py
29b4f2b43f6305d287897f6808e69adb954c8acf89b68ebcab4e9faace1cb1fa  tribunal/ui/theme.py
c03ddd9e5928d319c847ae5a54fdb9917fe61b0706660c490b57d9c3256151e7  tribunal/ui/components.py
4e66baab5f61827d467b1abc3ebaac89763464936c18db416222dbb50ebf99d4  tribunal/ui/state.py
4d6fb8490757c8f73f0f211dd0ff33128eadbc3ba30c9f8e2f53aa23828367a5  tribunal/ui/sidebar.py
994d34458ff953c32760589b076ce8ca7af2988cdcb861c2140596797cb04c57  tribunal/ui/dossier.py
94f79aca2396ca386ad1f102c4af7599c1a942858a6ce8dbbb175834ecd00a8b  tribunal/ui/courtroom.py
80d681b486fcdc253ed3142286365b7bc884c30e2231d8adcb5c2780c30b7cb1  tribunal/ui/arguments.py
0b4567f261a4254cf0fdfbc3cf0dd71a261b1649e408f6a22a89f9d5b911f390  tribunal/ui/chamber.py
795d9e41a610a2d18017083ef7e3fdc4a03242a6a7f6a82eec57dfb3f61b02c6  tribunal/ui/research.py
164ee8b4f5f822fa43e11c01a03a7252b6450fd9e8a6382b5c8fdde13306f8ea  tribunal/ui/audit_inspector.py
5de3804da9e337c1ae0083e8c6d8fe9027f2da8d5607e883541ab195b93581a5  tests/test_turn04_safeguards_ui.py
b59a13d16c9769042114da097c6a44c4ee601b047171384819e2f5557273d54a  tests/test_turn04_app.py
6c2cd9b416bbe40e8964b9b2ee538dde11eaa68a322ee6cc0697fe6338b14520  README.md
87a2d38a1f71eb9de5277b31fb4cc868e0e58d284fe6453a3d14fa44ab4a5e1e  CONTEXT.md
0b266e8182c832feb22564fc089634194703229fa93938ba6b007b7488078aeb  SPECIFICATION.md
41617a630039cd5646a5ec959b46b3da8c14536a09fe00172ae1b613d49e1257  docs/requirements-traceability.md
3af2d4fa18b930b60f986fbc5d7e162c3a278ed6352206928a354638c9a93a12  docs/development/turn-04.md
b73a27b5abb77096fc9a99851ffc9ddc8fc4f3685fa7cbc04899444b9475bd35  docs/verification/turn-04.md
```

## Build Turn 04B — Demonstration Quality and UI Refinement

2026-12-22 · OpenCode implemented Turn 04B on top of Turn 04 (base commit `f53101f`,
implementation commit `e69dcf9`); all changes are uncommitted. Full commands, observed
outputs, browser checks and limitations are in [Turn 04B verification](docs/verification/turn-04b.md);
decisions and files are in the [Turn 04B development log](docs/development/turn-04b.md), and
the asset-pack requirement matrix is in [case-pack compliance](docs/case-pack-compliance.md).
No commit, push, deployment or live provider call was made; no `.env` contents were read.
Historical `runs/` artifacts were untouched (137/137 SHA-256 checks OK).

- **Work products.** Added a separate curated synthetic prewritten demo client and honest
  zero-call/unavailable-usage provenance ([demo.py](tribunal/demo.py), [llm.py](tribunal/llm.py),
  [pipeline.py](tribunal/pipeline.py), [audit.py](tribunal/audit.py)); optional validated
  structured role fields and Arendt/limit guidance ([prompts.py](tribunal/prompts.py),
  [validate.py](tribunal/validate.py)); read-only approved/sanitized recorded-trial fixture
  replay with integrity/traversal/symlink gating and an honest empty default registry
  ([recorded.py](tribunal/recorded.py), [fixtures/recorded/](fixtures/recorded/),
  [courtroom.py](tribunal/ui/courtroom.py)); hardened approved-source Research Lab discovery
  with containment/symlink/size/depth/entry bounds, friendly non-path metadata and separated
  synthetic demo ([research_sources.py](tribunal/research_sources.py),
  [research.py](tribunal/ui/research.py)); descriptive fact titles preserving original text
  ([facts.py](tribunal/facts.py)); question-first homepage/metrics, action placement,
  descriptive evidence links, idle-metric hiding, side accents, concise empty states and
  direct demo navigation ([dossier.py](tribunal/ui/dossier.py),
  [arguments.py](tribunal/ui/arguments.py), [chamber.py](tribunal/ui/chamber.py),
  [courtroom.py](tribunal/ui/courtroom.py), [audit_inspector.py](tribunal/ui/audit_inspector.py),
  [components.py](tribunal/ui/components.py), [sidebar.py](tribunal/ui/sidebar.py)); and
  documentation updates (`README.md`, `CONTEXT.md`, `SPECIFICATION.md`,
  `docs/requirements-traceability.md`, `docs/case-pack-compliance.md`,
  `docs/development/turn-04b.md`, `docs/verification/turn-04b.md`).
- **Failing-first and final regression evidence.** Added `tests/test_turn04b_refinement.py`
  (8 tests) and `tests/test_turn04b_ui_security.py` (11 tests). Red baseline: refinement
  module `8 failed in 0.32s` (`/tmp/turn04b_red_refinement.log`); UI module failed at
  collection before `FACT_TITLES` existed. Two legacy Research Lab tests in
  `tests/test_turn04_app.py` were updated from the removed `research_path` input to
  monkeypatched approved-source/`research_source` controls without weakening assertions.
  Final offline suite with `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`:
  `114 passed in 35.47s`; rerun after documentation edits: `114 passed in 36.65s`.
- **Smoke, visual checks and historical integrity.** In a fresh temporary directory with
  explicit `--provider mock`, the six CLI steps and `OUT=<tmp> N_RUNS=2 REPS=2 ABL=2
  EXTRA="--provider mock" ./scripts/run_all.sh` exited 0. Curated runs recorded
  `synthetic_demo.kind=curated_prewritten`, `live_calls=false`, `provider_calls=0`,
  unavailable tokens/cost, 14 call-log records, PASS isolation checks and separate verdicts
  (NOT JUSTIFIED / JUSTIFIED / NOT JUSTIFIED). Headless Chromium at desktop 1440×1250 and
  mobile 390×844 covered all six sections plus the completed curated demo with zero page
  errors and zero horizontal overflow; screenshots/report are under `/tmp/turn04b-visual/`
  only. No live provider was configured or selected.
- **Verification boundary.** Curated text is synthetic/prewritten, not live model generation
  or semantic proof; no approved recorded fixture is registered yet; deterministic checks do
  not establish claim support, internal model independence, persona fidelity or grader
  accuracy. Live provider execution/failure/usage behavior, authentication/allow-listing,
  per-user rate/cost limits, cloud secret-store verification and formal WCAG/screen-reader
  testing remain unverified.
- **Content hashes (changed/new files excluding this audit file; current `CONTEXT.md` hash
  refreshed).**

```text
a61c0bd88c7f94c88cb583847f8aa3c54e163df9027b15ef468aae88c0ff0042  CONTEXT.md
9e4e03a881b53ba90a4a79f23f4275baeab5021e21acb8ae7ff236103644e91c  README.md
de371fe7c03c74c7d9ca0378e83edc3d633d0fc3c5a65a1ba0fca7b148fb8083  SPECIFICATION.md
e352d5f899d4ac89d2c3d3f0f4dd73e85709cea2a0a49e74e29270fb35394e76  docs/case-pack-compliance.md
c23194f3b388cc7b073c33ded55ece40445423e646cc202252e3bc2f2dc6d554  docs/development/turn-04b.md
8fa21fa470d6e69e85fcaa46f8faa9cb42995b7e279a1d5c22d2eed32d56bb22  docs/requirements-traceability.md
76a563417dce1c99136c45fc3aa7398e8ba963d7da19eb0997ceb407a7f1d1e1  docs/verification/turn-04b.md
0b1e9ac959ec0ce690e7182f1ab8e87811787a64c525a9e42beb1328244ee0d5  fixtures/recorded/README.md
88f7bbe1c4aeed5a7bca65ff830d47231ab34dae51696f817cbd2e63af312978  fixtures/recorded/index.json
b01f3d844568c08cc86a0c06376e9e86b4109671cd28a542627edaa48e2495fa  tests/test_turn04_app.py
5f954262d3449208b1d429eaff01632ed81fe7c39d408dce5c3f74ba49f1925e  tests/test_turn04b_refinement.py
9e5bddb2b38d5c7f3ecbeb1153d59da05ba59a378146c9e3df89de3fd27892ae  tests/test_turn04b_ui_security.py
bd526a718aa5b81d387da888a642d05206e609893318e81708d47ee9584d22d8  tribunal/audit.py
e1088226ce3da7b8ab1327bf4a5d2c5a24bfc87b937f271aa8432897f4682166  tribunal/demo.py
848ede9da9fead62eef7aa4933eb2376efbed4dd94dba162a7e79894b8d15167  tribunal/facts.py
b3f08c535751cc239342bd7714efc6136b9961bce74c72f1ce80ea7ecafd3623  tribunal/llm.py
eb2889b358267836e1f24c24e3827eb36848badee55153dd2400a5baf0399cf1  tribunal/pipeline.py
0d2a779b879bc60af271b26a0e0eadf09513ad38c1e2dde4c27ea13d5b54cd5b  tribunal/prompts.py
7f9befd8f63ea0250bc1888d8a25b24b097b37c6d042b54d127a74c16b923cc5  tribunal/recorded.py
f2c0f7485f3a15e5c12b820f5a905800cbddc81c5cdeb649bc7535789235b18b  tribunal/research_sources.py
1df91c2047adf7ef1a903727ac973596c1bd6db495b4209f68b11baf858edd74  tribunal/ui/arguments.py
03bff2f7c4a22f12d74452394d39541a2c359e5c8dfa583ae7e578da5af3a23c  tribunal/ui/audit_inspector.py
de43be0b936879388956ec7d2091136935c86359c8d2d96b4cd58bca7b7f620a  tribunal/ui/chamber.py
2741eb018bf17371cc81113cb035a2016dcc8193efc62698b79af468260e0125  tribunal/ui/components.py
e66cebdcf4edeb01afa84472794a4adee697db946898f222ea5c82d6629d623e  tribunal/ui/courtroom.py
9ce8300ed889466305338bd63f2f57fce0dedbed2844faa595939a5547b9709c  tribunal/ui/dossier.py
5948ac25067a32e95140c71fde4fff7ca14fc1b9c08712b4fb76f673d85f3f74  tribunal/ui/research.py
9f7d5c3df034e734ff273f45e24cbf7c00afd6316e476dc02790a3c5cdd25b99  tribunal/ui/sidebar.py
a1b8b79e1f1fb1cb232e87c99fd0d9cf8b4453a2aaf5dce94ad05a527c10de3e  tribunal/validate.py
```

## Build Turn 05 — Final Engineering and Deployment Readiness

2026-12-23 · OpenCode implemented Turn 05 on top of Turn 04B (base commit `0bd99df`); all
changes are uncommitted. Full commands, observed outputs, fresh-copy verification and
limitations are in [Turn 05 verification](docs/verification/turn-05.md) and
[final verification](docs/final-verification.md); decisions and files are in the
[Turn 05 development log](docs/development/turn-05.md); requirement rows TRB-25–TRB-32 are in
[requirements traceability](docs/requirements-traceability.md); the 16-slot matrix is in
[case-pack compliance](docs/case-pack-compliance.md). No commit, push, deployment, `.env` read
or live provider call was made.

- **Work products.** Added provider-independent registry/configuration for Gemini (default
  live), OpenRouter, generic OpenAI-compatible and offline mock with explicit > environment >
  Streamlit Secrets > default precedence, fixed managed endpoints, credential isolation,
  unsupported-parameter rejection and keyless snapshots ([llm.py](tribunal/llm.py),
  [cli.py](tribunal/cli.py), [scripts/run_all.sh](scripts/run_all.sh)); execution-time
  public safeguards with live disabled by default, operator allow-list, explicit confirmation,
  bounded calls/retries/timeouts, process-local rate/concurrency limits, duplicate-run guard
  and sanitized failures ([safeguards.py](tribunal/safeguards.py), [ui/state.py](tribunal/ui/state.py),
  UI modules); evidence-attribution corrections for profile-required admissions and corrected
  F6 title without altering fact text ([demo.py](tribunal/demo.py), [facts.py](tribunal/facts.py),
  [validate.py](tribunal/validate.py)); explicit synthetic/prewritten, simulated-review,
  model-review and human-verification distinctions persisted across pipeline, audit, reports,
  experiments, evaluations and UI ([pipeline.py](tribunal/pipeline.py), [audit.py](tribunal/audit.py),
  [report.py](tribunal/report.py), [experiments.py](tribunal/experiments.py),
  [evals.py](tribunal/evals.py), [prompts.py](tribunal/prompts.py)); offline mock-only CI,
  placeholder-only examples, dev requirements and documentation updates
  ([.github/workflows/ci.yml](.github/workflows/ci.yml), [.env.example](.env.example),
  [.streamlit/secrets.toml.example](.streamlit/secrets.toml.example),
  [requirements-dev.txt](requirements-dev.txt), [README.md](README.md),
  [docs/deployment.md](docs/deployment.md), [docs/provider-configuration.md](docs/provider-configuration.md),
  [docs/evaluation-methodology.md](docs/evaluation-methodology.md),
  [docs/final-verification.md](docs/final-verification.md),
  [docs/verification/turn-05.md](docs/verification/turn-05.md),
  [fixtures/recorded/README.md](fixtures/recorded/README.md), [CONTEXT.md](CONTEXT.md),
  [docs/development/turn-05.md](docs/development/turn-05.md),
  [docs/requirements-traceability.md](docs/requirements-traceability.md),
  [docs/case-pack-compliance.md](docs/case-pack-compliance.md)).
- **Failing-first and final results.** New `tests/test_turn05_readiness.py` (18 tests): initial
  red baseline `18 failed in 7.08s` (`/tmp/turn05_red.log`); first implementation pass
  `7 failed, 11 passed in 4.02s` (`/tmp/turn05_green1.log`); pre-final-docs suite `130 passed,
  2 failed in 41.12s` (missing docs only); final targeted `18 passed in 7.66s`; final clean-env
  offline suite `132 passed in 45.40s` (`/tmp/turn05_full_final.log`); fresh source copy excluding
  ignored `runs/`/`.env` `132 passed in 36.77s` (`/tmp/turn05-fresh.0pPcPU/fresh.log`). No prior
  test assertion was weakened.
- **Smoke, lint, integrity and boundary.** Seven offline mock CLI/batch/experiment/evaluation
  commands in a fresh temp directory exited `0`, preserved three separate verdicts, recorded 14
  call-log entries, manifest verification passed and synthetic/non-empirical flags were present.
  Critical Ruff check passed; live-disabled guard exited `1` with sanitized text and no artifacts;
  historical `runs/` 137/137 SHA-256 baseline checks OK. No live provider call, deployment or
  human verification occurred; rate/concurrency limits are process-local; approved recorded
  fixtures remain absent; supplied asset `.docx` formats 12 pages, so matrix slots 13–16 are
  labeled cross-check slots rather than invented pages.
- **Content hashes (changed/new files excluding this audit file).**

```text
6f29173a8cb2a734ebdacd6cb72055fbac6ca50a5a03ddf3e75d8d10e182becb  .env.example
fca204e61fa389fa2f6619d07b8e91f8d884da06b167b0eb7c6cc38e71c01bcc  .github/workflows/ci.yml
e1fdf37e3ea5ccd90f19e7f4f016bf3f28a301b40b3f7ff99d3a7313a96d30de  .streamlit/secrets.toml.example
1421b4feb6e8a0499d0f44c61c093327bbcb6a55279679bf288a79ff11782cef  CONTEXT.md
11aa9a98fc7d141155925ed9d9d78454236a3c2ab962eb3170ccf07133c015ea  README.md
4facff09bcbc54c89702d7cc8b3aae4099ab061d6eb61342c8a52e13063d3213  docs/case-pack-compliance.md
6e27eac845b93989ce967f91f68d3f238205035955bd377b233ce4733fb05ab7  docs/deployment.md
f6587048a85e4723d33fbbdadb50618b0603453b3d2f0d4e29b8131112a437bf  docs/development/turn-05.md
0dec8a410af5d5b60e46af8ec36fca27b522186411ea4fb00ecddcdc9bc30d44  docs/evaluation-methodology.md
35f5cf876fb836ee092b72e3a3a900b984b3b12d2ca9530bb177c46c1ce311c6  docs/final-verification.md
f8920b8a4455cd5a5ce9d8ae6023b389fcfb2d681bc647405f5b774e0a131eef  docs/provider-configuration.md
ad56b3879aa9ce77faad429918e3cf29e8a2c45095e721298b15edcc68afabf3  docs/requirements-traceability.md
9107ddcd199ba7ca04fada61faee3a68bb1a782180d72a52906ffd1f66a6f76d  docs/verification/turn-05.md
9effd7f8bcb4f46f9a9493e354bf055bd0c5403c6d67a7528e2e20559d042291  fixtures/recorded/README.md
026c5434547609cfa09758f49cb6c67ddef3b29755da111b9f4fa95426288c74  requirements-dev.txt
5af828945e89a34594c56844badb9b7d2e885e38bf77aa5871b65c6452efbb6e  scripts/run_all.sh
9f6829703cd7ee7a311475c736e4f6d2b59ebdd9e316deb8db9878460a739b04  tests/test_turn05_readiness.py
e718f300f93837971510b0b19d45cb53488a839d7b63f37d538550ff82c7be0a  tribunal/audit.py
7bd1e1f6eda385d7344e29a6f7c2a4be1d87fa4de087aac1c1725261bb07bd20  tribunal/cli.py
7066939341d1aea472b23e338e28e99a2432ba05ede6b95c5442a3dcb98a9d2b  tribunal/demo.py
d5a466f96b4904b71b593ce551ee7ed9f87f9e883378b09644dfc3bf279869a3  tribunal/evals.py
86b1566c0d64ac8909815fc7e48c5a10981fbacf6ce9d4cb5599de8e102a2b63  tribunal/experiments.py
8722225c5cc296f900c76806f48edbb1749cc81b15c9fa758a12cac53a936166  tribunal/facts.py
4c6c9170cb5572686f3d9cd4623ec1b1cf9ad7be3fd62a99cd2334fdc9a258b3  tribunal/llm.py
a2e2c5ec698d3489a053e05a138ad3e9a15ca670b7bccbaa8b9437a3b47d7133  tribunal/pipeline.py
ab1afa78bdde409eb8ddf23adffd1610e3681fca64fac00ea97e1e7342e25a73  tribunal/prompts.py
4addd45acc670c66951ce85ef9a5461a2384cab0fc22974bc3a741c85462010e  tribunal/report.py
0c48a5f6a94dd4896b69460c98d9dbd1ce918e164baaa5cdc999a63a03839226  tribunal/safeguards.py
0c3de2141343d19f710876afa9fc9e7fc9392ded68287af3dde446e55e96e745  tribunal/ui/audit_inspector.py
5c0694b2e5a88ddf5a7c825364757fd05754e8b3e6d87b2f91e02020ec66bfc3  tribunal/ui/chamber.py
acd3ea7155e6cb2b645c0a40b16b25d9256effc6359354aeaaba697e9cb60174  tribunal/ui/courtroom.py
01e5347e30420d1ed215ea769badf3f7669bf7b862883dd6a3697654639fca78  tribunal/ui/research.py
dbb31ee386e2a0902869d39a5cc04d093fbb5af05c1a9686f9cdab808d948383  tribunal/ui/sidebar.py
95e6fa52195495f9554f8dc058806c43a580949adaf454741e38e59070701083  tribunal/ui/state.py
003e8c1406d7de8110d1a1c972a027d8a7406bfd67616d915c788ed82384d7a6  tribunal/validate.py
```

## Turn 05B coding model handoff · 23 December 2026

At commit `6542953`, the student reported reaching the free coding-model limit. GPT-6.2 Astra was requested for OpenCode. Selection and successful execution remain unverified. See [Turn 05B](docs/development/turn-05b.md).

## Turn 05B implementation · 23 December 2026

OpenCode identified this coding session as **GPT-6.2 Astra**, provider `openai`,
model `gpt-6.2-astra`. Work began at `f5d5556`; prior ownership entries remain
historical. The application provider registry was not changed. Analysis of all
twelve drafts in the specified failed Gemini trial found new unsupported claims
during whole-draft repairs. Added local evidence guidance, path-restricted
corrections and full revalidation/review. The [development record](docs/development/turn-05b.md)
documents each advocate and the fresh-run decision. The [verification record](docs/verification/turn-05b.md)
identifies exact tested sources, failing-first evidence, 141 passing offline tests,
mock-only batch results and all 157 unchanged historical files. No new live result,
commit, push or deployment.

## Turn 05C — Semantic review consistency · 23 December 2026

GPT-6.2 Astra (`openai/gpt-6.2-astra`, OpenCode), from `bb3bd0a`.
The [development record](docs/development/turn-05c.md) compares all three
Daenerys drafts in the low-reasoning Gemini run. Corrected reviewer coverage,
generation and repair instructions, admission attribution and courtroom retry
configuration. No runtime provider change. [Verification](docs/verification/turn-05c.md):
4 red failures, 5 targeted tests green, 146 full-suite passes, six mock batch
stages and 177 verified historical files. No new live result, commit or push.

## Final documentation review · 23 December 2026

ChatGPT assisted with the page references. This supersedes the Turn 05 page-count estimate based on explicit breaks. The supplied rendering spans 16 pages, including the Mill ruling on page 13, Arendt on pages 14–15 and sources on page 16. No live inference was performed for this correction.

## Build Turn 06 — Public free-only execution and UI corrections · 23 December 2026

Turn 06 adds the server-side public OpenRouter free lane
(`tribunal/public_free.py`), free-only enforcement at configuration and request
boundaries, readiness/confirmation/quota management, requested-vs-responding model
recording, UI navigation and evidence-browser fixes, research experiment filtering
and prompt conciseness updates (`PROMPT_VERSION = "turn-06-v1"`). Private
Gemini execution and the offline mock path are unchanged. The red run for the new
tests was recorded before implementation; the full offline suite is green
(164 passed). No live provider call, credential, commit, push or deployment was
used. Historical `runs/` artifacts were hash-checked unchanged.

## Turn 07B — Free-only dual-version execution · 24 December 2026

Coding agent: OpenCode. Turn 07B was initiated by `opencode/mimo-v2.6-flash-free`
("MiMo-V2.6-Flash Free") and interrupted before completion; it is continued by
`opencode/nemotron-3-5-super-vl` ("Nemotron 3.5 Super VL (free)"). The development coding model
is independent of the Tribunal's participant and reviewer models. Earlier attribution
(GPT-6.2 Astra for Turns 05B/05C, GPT-5.6 Luna Fast for Turns 06B/06C, MiMo-V2.6-Flash Free
for Turn 07A) is preserved.

**Work recovered from MiMo (committed at `f03ae95`):** server-side public free lane
(`tribunal/public_free.py`) with `Settings.load(version=...)`, `PublicTrial`, shared `PublicQuota`,
`PublicClient`, `PublicRoutedClient`, `readiness` and `version_readiness`; canonical
model-identity normalization (`canonical_model_identity`, `MODEL_ALIAS_MAP`,
`MODEL_VARIANT_SUFFIXES`), aggregate identity status (`aggregate_identity_status`,
`IDENTITY_AGGREGATE_STATUSES`), per-participant `identity_report` in `tribunal/routing.py`;
audit/provenance capture of identity and shared quota in `tribunal/audit.py`,
`tribunal/pipeline.py`, `tribunal/provenance.py`, `tribunal/report.py`; `client_type` and
`participant_client` in `tribunal/routing.py`; and `execution_version` plumbing in
`tribunal/ui/state.py`.

**Incomplete/defective work found:** `public_free` was single-model (no per-participant V1/V2
config); quota tracked `client.used`/`client.deadline` per client (quota-multiplication risk);
duplicate detection compared raw strings only (aliases/:free variants not caught); no aggregate
`VERIFIED`/`UNVERIFIED`/`FAILED`/`NOT_APPLICABLE` status; no canonical identity normalization;
no version-aware readiness. Three committed regressions failed: `MockClient` requires an
out-of-band route when `client.complete()` is called directly; `build_routed_client` requires
an explicit `reviewer_model` for `multi_llm`; and pytest site initialization sets
`GEMINI_MODEL`/`TRIBUNAL_PROVIDER`, contaminating the private-Gemini resolution test.

**Work completed:** V1 (`TRIBUNAL_PUBLIC_SINGLE_MODEL`, one model for all seven participants)
and V2 (`TRIBUNAL_PUBLIC_MODEL_JON/TYRION/DAENERYS/GREY_WORM/KANT/MILL/ARENDT`, seven distinct
underlying models, canonical-alias-aware duplicate rejection), explicit identical
`TRIBUNAL_PUBLIC_REVIEWER_MODEL` across versions, rejection of `openrouter/free`, auto routers,
wildcards, paid IDs, arbitrary endpoints, browser overrides and malformed IDs, an incomplete V2
never disabling a correct V1, one shared trial lease/budget/deadline/window/cooldown/backoff
across all seven-plus-one clients with atomic reservation and reliable lease release, per-call
and aggregate identity verification, version-aware zero-network readiness with sanitized
reasons, and audit/provenance fields (execution version, assignment, reviewer model,
requested/responding identities, aggregate status, distinct requested/verified participant
counts, shared quota consumption) in context, call log, metrics, manifest and report.

**Failing-first evidence:** `tests/test_turn07b_public_free.py` was written before the fixes and
failed against the pre-fix state (37 failed at the interrupted checkpoint); after the
implementation and test corrections the file passes **48 passed**.

**Final offline results:** `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`
→ **239 passed in 60.46s** (baseline 191). `python -m ruff check` on changed files introduces
no new error categories; `git diff --check` clean; `compileall` clean. Mock CLI smoke passed
for both versions (`single_llm`: 1 distinct model; `multi_llm`: 7 distinct models) with separate
verdicts (NOT JUSTIFIED / JUSTIFIED / NOT JUSTIFIED) and no merged verdict. Stability,
order, ablation, persona and facts smoke tests passed on mock runs; Streamlit AppTests passed.
`runs/` artifacts unchanged (0 tracked, 0 newer than session date). No `.env`/credential read,
no API key or provider response body in any changed file, no live call, no commit, no push, no
deployment. Historical `runs/` artifacts were hash-checked unchanged. Details:
[development log](docs/development/turn-07.md) ·
[verification](docs/verification/turn-07b.md).

**Remaining limitations:** No live provider execution or deployment has occurred; real
cross-vendor responding-model identity, billing/quota behavior and Streamlit UI version
selection (Turn 07C) remain offline-only. Deterministic identity checks cannot prove semantic
independence between models. Provider availability is not claimed without a live call.

## Turn 07C verification note

Turn 07C UI work was initiated by Nemotron 3.5 Super VL (free) and continued by GPT-5.6 Luna in OpenCode. Version-specific results and audit bundles are preserved in-session without calls on selection; quota and cooldown protections remain active. Offline evidence: 21 targeted tests and two complete runs of 260 tests. Browser and live-provider verification remain outstanding.

## Turn 07D audit note

GPT-5.6 Luna (`openai/gpt-5.6-luna`) implemented the controlled cross-version research
view in OpenCode, preserving prior attribution. The view uses actual session result and
audit fields, keeps Version 1/Version 2 and all three judicial verdicts separate, reports
comparability limitations, and provides sanitized comparison exports. No live calls,
credentials, historical-run changes, commits, pushes, or deployment were performed.

## Turn 07E contract correction

Independent review compared `tribunal/comparison.py` with genuine routed mock pipeline
artifacts. The correction now reads canonical `identity_aggregate_status`,
`distinct_requested_participant_models`, `distinct_verified_participant_models`,
`advocate_order_shown_to_judges`, and metrics `counts`, while accepting legitimate
legacy aliases. Version mappings are validated as exactly seven participants: one
canonical underlying model for Version 1 and seven distinct models for Version 2.
Missing traces, verdicts, tokens, cost, and identity are unavailable rather than zero
or verified. GPT-5.6 Luna (`openai/gpt-5.6-luna`) performed this focused correction.

## Turn 08A provider failure diagnostics

The genuine deployed Version 1 failure was recorded accurately: four advocate provider
errors, no completed advocates or judges, and no known underlying provider cause. GPT-5.6
Luna (`openai/gpt-5.6-luna`) added sanitized HTTP/status, timeout, empty-response, JSON,
identity-safe and provider-category propagation without exposing response bodies or keys.
No live diagnostic was executed.

## Turn 08A diagnostic CLI correction

Independent testing identified and corrected three CLI defects: diagnose accessed a
nonexistent `provider` argument, routed through `PublicRoutedClient` without an explicit
advocate route, and did not validate connectivity JSON or advocate schema output. The
command now checks authorization before provider construction, uses the existing out-of-band
`("advocate", "jon")` route, performs one protected request, and emits sanitized result
metadata. GPT-5.6 Luna (`openai/gpt-5.6-luna`) added regression coverage; no live call ran.

## Turn 08B structured-output correction

GPT-5.6 Luna (`openai/gpt-5.6-luna`) added administrator-controlled public-lane JSON mode
and reasoning settings, strict Jon Snow advocate validation, and safe metadata for malformed
or truncated JSON. Diagnostic requests remain one-request, fixed-free-model calls with no
paid fallback. No live diagnostic was executed.

## Turn 08C structured-output reliability

Three genuine Nemotron diagnostics are recorded: 4096 tokens exhausted with no content;
8192 tokens produced content but invalid JSON; and 8192 tokens with reasoning disabled and
JSON mode enabled produced valid JSON rejected for missing argument, strongest_against,
doubt, and closing. Turn 08C corrected prefixed setting resolution, strengthened the
advocate/judge output contracts, and retained strict application validation. GPT-5.6 Luna
(`openai/gpt-5.6-luna`) performed the correction; no new live call was made.

## Turn 08D admission contract reliability

Two genuine Nemotron advocate diagnostics at 8192 tokens with reasoning and forced JSON
mode disabled returned complete JSON but repeated strict admission errors: admission 2
borrowed facts for a profile-only instruction and admission 5 lacked required evidence
facts. Turn 08D added an explicit admission basis table, profile-stable guidance, silent
self-checks, and exact admission-path validation feedback. GPT-5.6 Luna (`openai/gpt-5.6-luna`)
performed this focused correction; no live call was made.

## Turn 08E reviewer reliability

The failed deployed Version 1 audit showed successful reviewer observations placed inside
rejection arrays, including `none`, `acceptable; no change needed`, and correction `none`.
Turn 08E makes reviewer contracts violation-only, supports validated structured findings,
filters explicit non-violations, and preserves fail-closed behavior for malformed output.
Targeted repair paths now accept validated structured nested paths while retaining legacy
pipe-format compatibility. GPT-5.6 Luna (`openai/gpt-5.6-luna`) performed the offline
correction; no live calls were made.

## Turn 08E continuation

Independent replay showed the first normalization removed zero of the historical findings
because full legacy pipe-format entries were not parsed before classification. The reviewer
contract now has one structured format, while application compatibility parses legacy entries,
removes only affirmative successful observations, and retains ambiguous or contradictory
findings fail-closed. GPT-5.6 Luna performed this focused correction offline.

## Turn 08F final reviewer correction

Independent replay identified unsafe substring classification (`unacceptable` and
`irrelevant citation`) and repair planning that erased all valid paths when one historical
path was invalid. Turn 08F uses exact affirmative compliance classifications and preserves
safe existing leaf/list paths while retaining unresolved findings fail-closed. The previous
live Version 1 trial remains: 20 successful provider responses, Jon approved, three
advocates rejected, zero judges executed.

## Turn 09A professor compliance

Turn 09A adds explicit charge-sheet submission without duplicating official facts. The
workflow accepts the canonical official sheet or validates an agreed-format JSON upload,
rejecting altered facts/instructions and recording a submission hash. No live calls,
credentials, deployments, commits or pushes were used.

## Turn 09B.1 submission integration

Corrected Streamlit reset and stale-submission handling: method changes, replacement upload
changes, malformed/oversized uploads and reset clear active submission and confirmations
without deleting trial history. Academic execution validates the submitted canonical case
hash before provider construction. No live calls were made.

## Turn 09B.2 portable import and provenance

Turn 09B.2 adds bounded in-memory validation for user-imported audit ZIPs and binds the
validated submission record to completed runtime results. Imported bundles are explicitly
untrusted and read-only; checksum integrity is not authenticity. No live calls or historical
run changes were made.

## Turn 09B.4 persistence validation

Added genuine regression coverage for bounded imported-bundle validation, status-specific
completed/failed rules, trial identity consistency, and malformed completed results. The
import validator remains explicitly untrusted and read-only. GPT-5.6 Luna made this offline
correction; no live calls or historical runs were changed.

## Turn 09C — Independent execution-routing audit

Independent offline verification of commit 90c27f0:
- 288 tests passed in 103.92 seconds.
- Generic public execution hardcodes single_llm.
- Private academic execution does not enforce multi-model routing.
- Private assignment display uses conceptual mock assignments.
- Overlapping execution controls create ambiguity.

Decision: correct academic execution routing and simplify controls
before deployment. Preserve strict validation and free-only safeguards.
No live provider calls were made during this audit.

## Turn 09C academic execution correction

Corrected selected-version routing so the public free execution action runs the selected
academic version rather than hardcoding Version 1. Private Version 2 remains disabled when
seven distinct configured models are unavailable. Submission metadata is included in the
runtime context document. Offline verification only; no live execution is claimed.

## Turn 10A — Genuine Version 1 deployment verification

Date: 27 December 2026
Base commit: 3fe6bba

A genuine public free-only Version 1 trial was executed
through the deployed Streamlit application.

Trial ID: trial-74268cd37eb5408099fe8cec3105306b
Provider: OpenRouter
Model: nvidia/nemotron-3.5-super-vl:free

Observed evidence:
- 18 outbound requests against a 24-request budget.
- 19 recorded invocation entries.
- Zero unexpected responding model identities.
- Four advocates attempted.
- Zero advocates finally approved.
- Zero judges executed.
- Jon encountered public_quota during assignment review.
- Daenerys and Grey Worm repeatedly returned malformed
  targeted repair responses.
- Tyrion encountered JSON and evidence-label violations.
- Incomplete execution correctly withheld final verdicts.

Decision:
Improve bounded request scheduling, repair recovery and
failure diagnostics while preserving all academic review
requirements and free-only execution safeguards.

This trial is recorded as failed, not successful.

## Turn 10A live reliability correction

The public free execution action now dispatches the selected academic version. Repair
handling accepts a recognizable complete-draft response only as a candidate for full strict
validation and fresh review; malformed replacement mappings remain rejected. Offline
verification used no live provider calls and does not claim successful genuine execution.

## Turn 10B reliability fixes

Targeted repair now switches to bounded complete-draft fallback after a malformed targeted
response and extracts only requested paths onto the reviewed base. Public quota reservations
support deterministic bounded waiting through injected clock/sleeper functions while default
production saturation remains fail-fast. Offline tests only; no live calls were made.

## Turn 10B.1 quota waiting

PublicQuota active reservations now resolve clock and sleeper defaults at call time and wait
for rolling-window/provider-backoff capacity subject to trial deadline. Readiness remains
nonblocking. Offline deterministic scheduler coverage was added; no live calls were made.

## Turn 10B.1 — Independent verification correction

Independent offline testing confirmed production rolling-window
waiting and identified unnecessary waiting during provider-only
backoff when fewer than 15 requests were present.

Corrected the window calculation to apply only when saturated.
The proposed correction passed 50 focused offline tests in an
independent temporary repository copy.

No live model calls were performed during verification.

## Turn 10C — Genuine Version 1 live verification

Date: 27 December 2026
Base commit: ce6c07d
Trial ID: trial-1ef4e01ca87a43338533bddff97c3a3e

Provider: OpenRouter public free-only
Model: nvidia/nemotron-3.5-super-vl:free

Observed results:
- 18 outbound requests against a 24-request budget.
- Zero unexpected model identities.
- Jon Snow, Tyrion Lannister and Grey Worm approved.
- Daenerys exhausted three generation attempts.
- Judges correctly withheld pending advocate approval.
- No completed report or aggregate ruling published.
- No quota failure observed during this trial.

Confirmed reviewer discrepancy:
The reviewer demanded strongest_against.facts despite
the advocate schema requiring statement and answer only.

The reviewer also reported JSON parsing problems against
a draft already supplied as a parsed JSON object.

The final targeted repair returned an invalid mapping.

Decision:
Align reviewer responsibilities with deterministic validation
and improve final-attempt recovery without weakening semantic
review, academic requirements or execution safeguards.

## Turn 10C reviewer contract

Reviewer instructions now state that drafts are deterministically validated before semantic
review and prohibit invented parsing/transport defects or nonexistent strongest-against
schema fields. Deterministic contract checks reject contradictory findings fail-closed while
preserving semantic findings. Prompt version is turn-10c-v1.

## Turn 10C.1 reviewer recovery

Reviewer contract contradictions are now retried against the unchanged draft within the
review lifecycle rather than consuming a generation retry. Final-generation repair planning
accounts for remaining attempts, and transport contradiction detection no longer treats
ordinary trailing-sentence semantic criticism as a JSON defect. Offline only.

## Turn 10C.2 reviewer isolation

Reviewer corrective re-reviews now serialize the exact assignment/input/draft JSON envelope;
contract guidance is embedded inside the assignment string. Original actionable semantic
findings are preserved when a corrective review fixes only a structural contradiction. No
live calls were made.

## Turn 10C.3 reviewer recovery

Persistent reviewer-only contract contradictions now terminate after one corrective
same-draft review rather than regenerating the participant repeatedly. Original reviewer
records are retained, and observed impossible JSON transport allegations are detected using
category/path/claim/evidence context without flagging ordinary semantic trailing-sentence
criticism.

## Turn 10C.3 — Independent verification correction

Independent scripted reviewer testing reproduced persistent
reviewer contradictions consuming nine invocations and incomplete
parent-generation linkage for corrective reviewer calls.

A focused correction distinguishes actionable semantic findings
from reviewer contract contradictions and retains both initial
and corrective reviewer call identifiers.

Independent temporary-copy verification:
- Persistent reviewer contradiction: three invocations.
- Reviewer child-call linkage: 2/2.
- Overall isolation report: PASS.
- Focused regression tests: 17 passed.

No live execution was performed during this verification.
Full corrected-suite verification remains subject to CI.

## Turn 10D standard academic policy

Public free academic execution now supports an explicit standard_academic policy: seven
participant generations with no auxiliary semantic reviewer calls. Enhanced semantic review
remains available to nonstandard/advanced execution paths. Strict deterministic validation
and complete seven-participant completion gates remain unchanged.

## Turn 10D.1 provenance correction

Standard academic results now record `reviewed: false` and semantic review `not_performed`
while remaining completed when all seven structural validations pass. Enhanced runs retain
reviewed status. Review policy and verification status are persisted in context, manifest
and results. No live calls were made.

## Turn 10D.2 final correctness

Completed standard reports now distinguish execution completion, structural validation,
semantic review not performed and human verification not performed. Standard public minimum
call validation is seven; enhanced requirements remain fourteen. ISO-07 is not applicable
for intentional standard runs without reviewer calls, and standard retry prompts retain the
previous draft and validation errors.

## Turn 10D.3 final corrections

Standard retries now always include the rejected participant's prior draft and precise
validation errors, independent of semantic review policy. Courtroom disclosures distinguish
seven-call standard execution from fourteen-call enhanced/private execution. Behavioral
coverage was added for the retry context and policy wiring; no live calls were made.

## Turn 10E judicial question identifiers

Full judge prompts now present stable judge-specific question IDs while preserving official
question text in the canonical profile source. Validator compatibility accepts exact legacy
question text and validates ID-based entries deterministically. Prompt version is
turn-10e-v1. The genuine Kant failure (10 outbound requests, no completed report) remains
recorded as failed evidence; no live rerun was made.

## Turn 10E.1 canonical question reconstruction

Full judge ID-based outputs are now normalized to canonical profile question text in judge
results after deterministic validation. Reordered IDs are mapped explicitly, legacy exact
text remains compatible, and ablation variants exclude question IDs. Offline ID-only tests
cover all three judges; no live calls or historical artifacts were changed.
