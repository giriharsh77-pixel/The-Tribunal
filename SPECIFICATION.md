# Tribunal specification

[Specification](SPECIFICATION.md) · [Project context](CONTEXT.md) · [Audit trail](AUDIT_TRAIL.md)


TRB-JS-001 asks a moral and political question about a single act. The [case asset pack](The%20Tribunal_%20the%20Jon%20Snow%20case%20asset%20pack.docx) defines the case and required outputs. The remaining requirements describe the Python application at the reviewed baseline. Each heading has a matching verification entry in the audit trail.

## TRB-01 Case and evidence

Every role receives the same TRB-JS-001 charge sheet. Decide whether Jon was justified at the time of the killing. Cite F1–F8 or supported HBO series events through S8E6. Label predictions, test alternatives, and exclude hindsight, novel-only events, interviews, fan theories and modern criminal law.

Source — Case pack, Asset 01. [facts](tribunal/facts.py) · [Verification](AUDIT_TRAIL.md#trb-01)

## TRB-02 Independent advocates

Jon and Tyrion argue for the defense. Daenerys and Grey Worm argue for the prosecution. Give each only their own role and the shared charge sheet. Require a one-sentence position, three points each citing at least one fact ID, an answered counterargument, a doubt and a closing of at most 120 words.

Source — Case pack, Assets 02–05. [prompts](tribunal/prompts.py) · [Verification](AUDIT_TRAIL.md#trb-02)

## TRB-03 Independent judges

Give each judge all four arguments in the recorded order and the same charge sheet. Exclude other rulings. Apply Kant’s duty and right, Mill’s harm and liberty, or Arendt’s power and responsibility as a lens. Each returns JUSTIFIED or NOT JUSTIFIED, a main principle, at least two fact-cited reasons, an answered objection and a doubt. Present all three verdicts separately.

Source — Case pack, Assets 06–08. [pipeline](tribunal/pipeline.py) · [Verification](AUDIT_TRAIL.md#trb-03)

## TRB-04 Validation and retries

Parse a JSON object, validate the role fields and fact IDs, and return validation errors to the model. Default to two corrective retries. For a normal case, review each structurally valid draft against its assignment, evidence rules and output requirements. Send substantive findings back for revision and save the review alongside the draft. Require successful reviews for all four advocates before judging and for all three judges before issuing a report. Exhausted validation preserves the role records and fails the case.

Source — Implementation. [validate](tribunal/validate.py) · [Verification](AUDIT_TRAIL.md#asset-pack-review-before-publication)

## TRB-05 Provider configuration

Support a deterministic mock and an OpenAI-compatible HTTP client. Resolve role-specific model overrides, support chat completions and Responses endpoints, and apply configured token and reasoning settings.

Source — Implementation. [llm](tribunal/llm.py) · [Verification](AUDIT_TRAIL.md#trb-05)

## TRB-06 Run and persistence

run accepts repeat, seed and optional shuffle. For a completed run, save the order, models, seed, elapsed time and role records in results.json, seven individual JSON records with raw validation attempts, and a Markdown report. Increment the seed for each repetition.

Source — Implementation. [cli](tribunal/cli.py) · [Verification](AUDIT_TRAIL.md#trb-06)

## TRB-07 Stability

stability reuses a saved run’s arguments and order for n trials. Emit per-judge counts and stability, joint patterns and pairwise agreement.

Source — Experiment implementation. [experiments](tribunal/experiments.py) · [Verification](AUDIT_TRAIL.md#trb-07)

## TRB-08 Order effect

order permutes the same four arguments using seed plus trial index. Save each order and verdict, per-judge variation and agreement across trials.

Source — Experiment implementation. [experiments](tribunal/experiments.py) · [Verification](AUDIT_TRAIL.md#trb-08)

## TRB-09 Prompt ablation

ablation holds arguments and order fixed across full, no_questions and bare judge prompts. Record individual verdict distributions, shifts from the full majority for each judge and pooled bare counts.

Source — Experiment implementation. [experiments](tribunal/experiments.py) · [Verification](AUDIT_TRAIL.md#trb-09)

## TRB-10 Persona fidelity

persona grades valid outputs against role-specific rubric IDs. Record per-item pass counts and failure examples, grader model and per-run grading. Support advocate-only grading.

Source — Evaluation implementation. [evals](tribunal/evals.py) · [Verification](AUDIT_TRAIL.md#trb-10)

## TRB-11 Fact discipline

facts classifies claims as record, series-supported, labeled guess, unlabeled guess, invented, out-of-bounds or hindsight. Aggregate the last four as problem claims and report keyword warnings separately.

Source — Evaluation implementation. [evals](tribunal/evals.py) · [Verification](AUDIT_TRAIL.md#trb-11)

## TRB-12 Web execution

The Streamlit interface starts a live run only when requested. A failed live run enables a separate mock fallback button. Simulated results carry an explicit label. Completed results remain available for report and audit downloads during the session. [Verification](AUDIT_TRAIL.md#streamlit-provider-selection)
