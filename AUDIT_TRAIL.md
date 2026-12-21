# Tribunal audit trail

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md)


## Baseline review

2026-12-21 · Codex reviewed the working folder, created the three linked documents and ran offline verification. No commit was available to establish historical authorship. Use the [file inventory](CONTEXT.md#file-inventory) to identify the exact source and saved evidence reviewed.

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

[Validation and retries](SPECIFICATION.md#trb-04-validation-and-retries) · [Execution](CONTEXT.md#execution) · [validate](tribunal/validate.py)

Mock tests cover recovery, exhaustion, validators and advocate failure. Invalid-judge display inspected in report.py. [Evidence](AUDIT_TRAIL.md#offline-verification)

### TRB-05

[Provider configuration](SPECIFICATION.md#trb-05-provider-configuration) · [Configuration](CONTEXT.md#configuration) · [llm](tribunal/llm.py)

Mock exercised through the CLI. HTTP request construction inspected. Live transport unverified in this review. [Evidence](AUDIT_TRAIL.md#offline-verification)

### TRB-06

[Run and persistence](SPECIFICATION.md#trb-06-run-and-persistence) · [Execution](CONTEXT.md#execution) · [cli](tribunal/cli.py)

Two fresh shuffled mock runs completed. Historical reports and individual records reconciled. [Evidence](AUDIT_TRAIL.md#saved-case-trace)

### TRB-07

[Stability](SPECIFICATION.md#trb-07-stability) · [Experiments](CONTEXT.md#experiments) · [experiments](tribunal/experiments.py)

Mock command completed and saved summary inspected. [Evidence](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/experiments/stability.json)

### TRB-08

[Order effect](SPECIFICATION.md#trb-08-order-effect) · [Experiments](CONTEXT.md#experiments) · [experiments](tribunal/experiments.py)

Mock command completed. Historical trial rows retain the orders shown. [Evidence](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/experiments/order_effect.json)

### TRB-09

[Prompt ablation](SPECIFICATION.md#trb-09-prompt-ablation) · [Experiments](CONTEXT.md#experiments) · [experiments](tribunal/experiments.py)

Mock command and bare-prompt test passed. Bare prompt still includes a judge-specific role marker. [Evidence](runs/gemini-full/20261221-145519-gemini-helium__gemini-helium-r01/experiments/ablation.json)

### TRB-10

[Persona fidelity](SPECIFICATION.md#trb-10-persona-fidelity) · [Experiments](CONTEXT.md#experiments) · [evals](tribunal/evals.py)

Mock evaluation completed. Historical grader assessments available. Human agreement unverified. [Evidence](runs/gemini-full/evals/persona_fidelity.json)

### TRB-11

[Fact discipline](SPECIFICATION.md#trb-11-fact-discipline) · [Experiments](CONTEXT.md#experiments) · [evals](tribunal/evals.py)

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

2026-12-21 · Codex implemented the follow-up to the [conformance review](#asset-pack-conformance-review). The [validation requirement](SPECIFICATION.md#trb-04-validation-and-retries) and [execution context](CONTEXT.md#execution) describe the new normal case path. The original inventory and conformance findings above refer to the pre-change baseline.

- **Work.** The [review prompt](tribunal/prompts.py) checks each draft against its actual role instructions, charge sheet and required output. The [pipeline](tribunal/pipeline.py) saves the reviewer’s raw response and categorized findings under the corresponding draft attempt, returns findings to the author, and withholds a completed case on exhausted review. The [CLI](tribunal/cli.py) reserves a fresh case directory. The [mock provider](tribunal/llm.py) simulates successful review.
- **Regression evidence.** The [tests](tests/test_pipeline.py) use a scripted review to reject an unlabeled prediction, accept its revision, reject a judge’s missing role obligation, and fail closed on an incomplete reviewer response. The offline pytest command above passed all 14 tests. A temporary mock batch using the same command as above with N_RUNS=2, REPS=1 and ABL=1 completed all six commands. Both aggregate files contained successful nested review records for all seven roles.
- **Verification boundary.** Historical Gemini runs retain their original outputs. Fresh testing establishes correction, rejection and persistence behavior offline. Detection accuracy on new live model outputs remains unmeasured. The prompt-variant experiments continue to measure direct judge responses.

## Streamlit provider selection

2026-12-21 · Codex implemented [TRB-12](SPECIFICATION.md#trb-12-web-execution) in the [web interface](CONTEXT.md#web-interface). Streamlit AppTest with injected client responses verified that launch makes no model call, the primary button requests the live provider, a live error reveals the manual fallback, and selecting fallback labels the output as simulated. A session rerun made no additional call. The existing 14 tests passed. Verification used local app execution and did not contact a model endpoint or publish a cloud deployment.
