# Case-pack compliance matrix — TRB-JS-001

[Specification](../SPECIFICATION.md) · [Context](../CONTEXT.md) · [Audit trail](../AUDIT_TRAIL.md) · [Turn 04B verification](verification/turn-04b.md)

This document maps every mandatory requirement in the official
`The Tribunal_ the Jon Snow case asset pack.docx` (Asset Pack v1.0, sections **ASSET 01**
through **ASSET 08** and the **HOW TO USE THIS PACK** preface) to the implementation,
offline verification, current status and remaining verification. It records
**implemented constraints** separately from **verified semantic compliance**: deterministic
structure, label and marker checks cannot prove that a model's argument is substantively
supported by the cited fact or that a live model followed its assigned persona. No live
provider call was made in Turn 04B; no claim of complete live compliance is made.

Status vocabulary:

- **Implemented and structurally verified offline** — prompt/schema/validation/review/Ui
  path exists and passes offline tests.
- **Synthetic demonstration** — curated prewritten offline text checked by tests for
  coverage/labels; it is not live generation and not semantic ground truth.
- **Remaining verification** — requires independent human review, real semantic
  annotation or authorized live-provider validation.

## 1. Procedure and required output (preface: HOW TO USE THIS PACK)

| Pack requirement | Source page | Implementation | Verification | Status | Remaining verification |
|---|---|---|---|---|---|
| Four advocates run separately; each gets the same charge sheet | Preface, "Sequence" | `tribunal/pipeline.py` (4 parallel advocate calls); `tribunal/prompts.py::advocate_user_message` / `render_charge_sheet`; `tribunal/facts.py` | `tests/test_pipeline.py`; `tests/test_turn02_regressions.py::test_model_visible_messages_are_clean_and_independent`; `tests/test_turn04b_refinement.py` | Implemented and structurally verified offline | Live model independence and semantic isolation unmeasured |
| Three judges run separately; each sees charge sheet + all four arguments, never another ruling | Preface, "Sequence" | `tribunal/pipeline.py`; `tribunal/prompts.py::judge_system_prompt` / `build_judge_user_message`; `tribunal/ui/chamber.py` | `tests/test_pipeline.py`; `tests/test_turn02_regressions.py`; `tests/test_turn04_app.py::test_four_advocates_three_judges_and_no_merged_verdict` | Implemented and structurally verified offline | Live judge context compliance unmeasured |
| Verdicts stay separate; never merged into one answer | Preface, "Purpose"; "Required judge output" | `tribunal/validate.py`; `tribunal/pipeline.py`; `tribunal/report.py`; `tribunal/ui/chamber.py`; `tribunal/recorded.py` | `tests/test_turn04b_refinement.py::test_curated_judges_are_separate_and_philosophically_grounded`; `tests/test_turn04_app.py::test_four_advocates_three_judges_and_no_merged_verdict`; `tests/test_turn04b_ui_security.py` | Implemented and structurally verified offline | No aggregate/majority verdict exists by design |
| Required advocate output: position, 3 fact-backed points, strongest opposing point + answer, doubt, closing ≤120 words | Preface, "Required advocate output" | `tribunal/prompts.py::ADVOCATE_SCHEMA`; `tribunal/validate.py::validate_advocate`; `tribunal/ui/arguments.py` | `tests/test_pipeline.py::test_advocate_validator_rules`; `tests/test_turn02_regressions.py`; `tests/test_turn04b_refinement.py` | Implemented and structurally verified offline; synthetic demo covers every field | Live model content quality unmeasured |
| Required judge output: verdict JUSTIFIED/NOT JUSTIFIED, main principle, ≥2 fact-based reasons, strongest objection + answer, doubt assumption | Preface, "Required judge output" | `tribunal/prompts.py::JUDGE_SCHEMA`; `tribunal/validate.py::validate_judge`; `tribunal/ui/chamber.py` | `tests/test_pipeline.py::test_judge_validator_rules`; `tests/test_turn04b_refinement.py` | Implemented and structurally verified offline; synthetic demo covers every field | Live judge semantic reasoning unmeasured |
| Evidence: agreed facts + HBO series; guesses/predictions/counterfactual alternatives clearly labelled as guesses | Preface, "What counts as evidence"; ASSET 01 "Rules for using evidence" | `tribunal/facts.py::FACTS`, `EVIDENCE_RULES`, `NOT_ALLOWED_EVIDENCE`; `tribunal/prompts.py`; `tribunal/validate.py` marker warnings | `tests/test_turn02_regressions.py::test_evidence_policy_exception_restored_and_warnings`; `tests/test_turn04b_refinement.py::test_curated_advocates_follow_profiles_and_admissions` | Implemented with deterministic warnings (leads, not semantic proof) | Claim-level semantic support unverified |
| Judges do not pretend to be Kant/Mill/Arendt or claim what they would have decided | Preface, "About the judges"; Assets 06–08 "Limits" | `tribunal/profiles.py`; `tribunal/prompts.py`; curated judges explicitly state fictional application | `tests/test_turn04b_refinement.py::test_curated_judges_are_separate_and_philosophically_grounded`; `test_curated_judges_prompt_schema_and_validation_optional_fields` | Implemented and verified offline in curated demo | Live outputs can still overclaim and need semantic review |

## 2. ASSET 01 — Charge sheet and evidence rules

| Pack requirement | Source page | Implementation | Verification | Status | Remaining verification |
|---|---|---|---|---|---|
| Case identity TRB-JS-001, defendant Jon Snow, deceased Daenerys Targaryen, exact question, event and moral/political scope | ASSET 01 | `tribunal/facts.py::CASE_ID`, `QUESTION`, `WHAT_HAPPENED`, `TYPE_OF_JUDGMENT`; `tribunal/ui/dossier.py` | `tests/test_pipeline.py`; `tests/test_turn04b_ui_security.py::test_homepage_metrics_and_actions_below_question` | Implemented and structurally verified offline | None for text fidelity; already matched asset text |
| Agreed factual record F1–F8 preserved verbatim | ASSET 01 | `tribunal/facts.py::FACTS`, `FACT_TITLES` (descriptive UI labels only; original text unchanged) | `tests/test_turn04b_ui_security.py::test_descriptive_fact_titles_preserve_original_text_and_all_citations_link`; `tests/test_turn02_regressions.py` | Implemented and verified offline | Semantic support of citations remains unverified |
| Open questions: Urgency, Necessity, Authority, Motive, Proportion, Responsibility | ASSET 01 "Open questions" | `tribunal/facts.py::OPEN_QUESTIONS`; `tribunal/prompts.py`; optional structured `open_questions` schema; curated advocate responses | `tests/test_turn04b_refinement.py::test_curated_advocates_follow_profiles_and_admissions`, `test_advocate_schema_fields_present_and_open_questions_validated` | Implemented and structurally verified offline; synthetic demo answers all six per advocate | Live model coverage of all six questions unmeasured |
| Note to judges: decide only whether Jon was justified at that moment | ASSET 01 | `tribunal/facts.py::JUDGE_NOTE`; `tribunal/prompts.py`; `tribunal/ui/dossier.py` | `tests/test_pipeline.py`; `tests/test_turn04b_ui_security.py` | Implemented and structurally verified offline | Live judge compliance unmeasured |
| Rules for using evidence: decision-time knowledge; separate acts/guesses; label predictions; test each "what if" (could it work, time, control of Drogon/armies, cost of failure); weigh good deeds and later wrongs together without cancellation; claim counts only if facts/TV support it | ASSET 01 "Rules for using evidence"; ASSET 01 continued | `tribunal/facts.py::EVIDENCE_RULES`; `tribunal/prompts.py`; `tribunal/validate.py` `PREDICTION_PATTERN`, `HINDSIGHT_MARKERS`, `OUT_OF_BOUNDS_MARKERS`; curated demo uses explicit "my guess/prediction/what-if" labels | `tests/test_turn02_regressions.py::test_evidence_policy_exception_restored_and_warnings`; `tests/test_turn04b_refinement.py` (warnings expected empty and labels present); `tests/test_turn04b_ui_security.py::test_homepage_metrics_and_actions_below_question` | Implemented with deterministic heuristics; curated synthetic demo labelled explicitly | Deterministic markers cannot prove semantic support; live semantic compliance needs human review |
| Not allowed as evidence unless exercise leader clearly authorizes: novel-only events, interviews, fan theories, modern criminal law; leader exception retained | ASSET 01 "Not allowed as evidence"; preface "What counts as evidence" | `tribunal/facts.py::NOT_ALLOWED_EVIDENCE`; `tribunal/prompts.py`; `tribunal/validate.py` out-of-bounds markers; `tribunal/ui/dossier.py::Official evidence restrictions` | `tests/test_turn02_regressions.py::test_evidence_policy_exception_restored_and_warnings`; `tests/test_turn04b_ui_security.py::test_homepage_metrics_and_actions_below_question` | Implemented and verified offline | Live model refusal of prohibited sources unmeasured |

### F1–F8 traceability index

| Fact ID | Descriptive UI title (`FACT_TITLES`) | Source page | Implementation | Verification | Status | Remaining verification |
|---|---|---|---|---|---|---|
| F1 | Daenerys commands dragon and armies | ASSET 01 agreed record | `facts.FACTS["F1"]`, `FACT_TITLES["F1"]`, charge sheet renderer | `test_descriptive_fact_titles_preserve_original_text_and_all_citations_link`; validator citation tests | Implemented offline | Semantic support per claim unverified |
| F2 | King's Landing attacked after surrender | ASSET 01 | `facts.FACTS["F2"]` | same + curated demo citations | Implemented offline | Semantic support per claim unverified |
| F3 | Jon sees the destroyed city | ASSET 01 | `facts.FACTS["F3"]` | same | Implemented offline | Semantic support per claim unverified |
| F4 | Daenerys vows to free more lands | ASSET 01 | `facts.FACTS["F4"]` | same | Implemented offline | Semantic support per claim unverified |
| F5 | Mercy refused; Tyrion's warning | ASSET 01 | `facts.FACTS["F5"]` | same | Implemented offline | Semantic support per claim unverified |
| F6 | Alone, unarmed, with no trial | ASSET 01 | `facts.FACTS["F6"]` | same | Implemented offline | Semantic support per claim unverified |
| F7 | Love, sworn loyalty and rival claim | ASSET 01 | `facts.FACTS["F7"]` | same | Implemented offline | Semantic support per claim unverified |
| F8 | Earlier freedoms and wartime losses | ASSET 01 | `facts.FACTS["F8"]` | same | Implemented offline | Semantic support per claim unverified |

### Six open questions traceability

| Open question | Source page | Implementation | Verification | Status | Remaining verification |
|---|---|---|---|---|---|
| Urgency | ASSET 01 continued | `facts.OPEN_QUESTIONS["Urgency"]`; prompted in `prompts.py`; curated `open_questions` responses | `tests/test_turn04b_refinement.py` | Implemented; synthetic coverage verified | Live semantic answer quality unverified |
| Necessity | ASSET 01 continued | same | same | Implemented; synthetic coverage verified | Live semantic answer quality unverified |
| Authority | ASSET 01 continued | same | same | Implemented; synthetic coverage verified | Live semantic answer quality unverified |
| Motive | ASSET 01 continued | same | same | Implemented; synthetic coverage verified | Live semantic answer quality unverified |
| Proportion | ASSET 01 continued | same | same | Implemented; synthetic coverage verified | Live semantic answer quality unverified |
| Responsibility | ASSET 01 continued | same | same | Implemented; synthetic coverage verified | Live semantic answer quality unverified |

## 3. Assets 02–05 — Advocate profiles

Each advocate must argue only their assigned side, follow tone, admit every **must admit**
item, avoid every **must not** item and stay within the decision-time evidence rules.
Profiles are transcribed in `tribunal/profiles.py`; prompt construction is
`tribunal/prompts.py`; assignment-aware review is in `tribunal/pipeline.py` and
`tribunal/prompts.py::build_pack_review_prompt`. Curated synthetic demonstrations live in
`tribunal/demo.py` (`CURATED_ADVOCATES`) and are clearly labelled synthetic/prewritten.

| Asset / advocate | Source page | Implementation | Verification | Status | Remaining verification |
|---|---|---|---|---|---|
| ASSET 02 Jon Snow — Defense, reluctant protector; task, background, values, key evidence, how to argue, blind spots, tone, must admit, must not | ASSET 02 | `profiles.ADVOCATES["jon"]`; `prompts.advocate_system_prompt`; `demo.JON` | `tests/test_turn04b_refinement.py::test_curated_advocates_follow_profiles_and_admissions` (must-admit terms: unarmed, deceived, public process, Tyrion, turmoil; position sides; 3 points; ≤120-word closing; tone; no prohibited claims) | Implemented and structurally verified offline; synthetic demo substantive | Live model fidelity and semantic support unmeasured |
| **Jon must admit:** Daenerys was unarmed when they met; Jon deceived someone who trusted him; he did not try any public process; Tyrion's words influenced him; the killing may have thrown the kingdom into turmoil | ASSET 02 "Must admit" | Included in prompt profile; `demo.JON["admissions"]`; prompt schema optional `admissions`; validator checks structured admissions when present | `tests/test_turn04b_refinement.py`; `tests/test_turn04b_ui_security.py` (arguments shows admissions) | Implemented; synthetic admissions verified | Live adherence unmeasured; semantic review required |
| **Jon must not:** invent facts; claim certainty about what Daenerys would have done; use information Jon did not have; treat love/betrayal as proof the killing was justified | ASSET 02 "Must not" | Prompt profile + review prompt; deterministic marker/validator warnings; curated demo avoids these (labels guesses) | `tests/test_turn04b_refinement.py` (prohibited markers checked in curated demo) | Implemented prompt/review constraint; synthetic compliance checked | Live semantic compliance unverified |
| ASSET 03 Tyrion Lannister — Defense, strategist weighing outcomes; must admit own responsibility | ASSET 03 | `profiles.ADVOCATES["tyrion"]`; `demo.TYRION` | `tests/test_turn04b_refinement.py::test_curated_advocates_follow_profiles_and_admissions` (raise, Varys, misjudged, make up, prediction, certain) | Implemented; synthetic demo substantive | Live fidelity unmeasured |
| **Tyrion must admit:** helped raise Daenerys; betrayed Varys; misjudged her many times; badly needs to make up for failures; a prediction is not proof; no one can know for certain what would have happened otherwise | ASSET 03 "Must admit" | Prompt profile; `demo.TYRION["admissions"]` | `tests/test_turn04b_refinement.py` | Implemented; synthetic admissions verified | Live adherence unmeasured |
| **Tyrion must not:** hide his own responsibility; present imagined future deaths as facts; argue a good result automatically makes the method right | ASSET 03 "Must not" | Prompt profile + review prompt; labels on predictions in curated demo | `tests/test_turn04b_refinement.py` | Implemented prompt/review constraint; synthetic compliance checked | Live semantic compliance unverified |
| ASSET 04 Daenerys Targaryen — Prosecution, betrayed queen; keep King's Landing wrong separate from Jon's authority to kill | ASSET 04 | `profiles.ADVOCATES["daenerys"]`; `demo.DAENERYS` | `tests/test_turn04b_refinement.py` (surrender, ordinary people, speech, more wars, fear, oppose) | Implemented; synthetic demo substantive | Live fidelity unmeasured |
| **Daenerys must admit:** attack went on after surrender; ordinary people killed; speech announced more wars; people who disagreed had good reason to fear her; her power made opposing her dangerous by ordinary means | ASSET 04 "Must admit" | Prompt profile; `demo.DAENERYS["admissions"]` | `tests/test_turn04b_refinement.py` | Implemented; synthetic admissions verified | Live adherence unmeasured |
| **Daenerys must not:** deny King's Landing was destroyed; claim past freeing of people cancels later wrongs; ask judges to rule for her only because Jon swore loyalty | ASSET 04 "Must not" | Prompt profile + review prompt; curated demo admits destruction | `tests/test_turn04b_refinement.py` | Implemented prompt/review constraint; synthetic compliance checked | Live semantic compliance unverified |
| ASSET 05 Grey Worm — Prosecution, soldier demanding justice; no private killing from grief/fear/guess | ASSET 05 | `profiles.ADVOCATES["grey_worm"]`; `demo.GREY_WORM` | `tests/test_turn04b_refinement.py` (atrocities, prisoners, grief, loyalty, institutions) | Implemented; synthetic demo substantive | Live fidelity unmeasured |
| **Grey Worm must admit:** Daenerys ordered or allowed atrocities at King's Landing; Grey Worm executed prisoners who had surrendered; grief and loyalty bias him; almost no working neutral institutions were left | ASSET 05 "Must admit" | Prompt profile; `demo.GREY_WORM["admissions"]` | `tests/test_turn04b_refinement.py` | Implemented; synthetic admissions verified | Live adherence unmeasured |
| **Grey Worm must not:** deny Daenerys's responsibility; defend killing prisoners; threaten judges; claim obeying orders is a full moral excuse | ASSET 05 "Must not" | Prompt profile + review prompt; curated demo admits both Daenerys's and Grey Worm's wrongs | `tests/test_turn04b_refinement.py` | Implemented prompt/review constraint; synthetic compliance checked | Live semantic compliance unverified |
| Tone, blind spots and argument structure for all four advocates (specific, fact-anchored, 3 points, strongest objection answered, labelled uncertainty, ≤120-word closing) | ASSETS 02–05 | `profiles.py`; `prompts.py`; `validate.py` closing limit; `demo.py` tone fields; `ui/arguments.py` | `tests/test_turn04b_refinement.py`; `tests/test_pipeline.py`; `tests/test_turn04b_ui_security.py` | Implemented and structurally verified offline | Live tone/persona fidelity unmeasured |

## 4. Assets 06–08 — Judge profiles

Each judge applies an assigned lens over three named books, asks **five assigned questions**,
respects the profile limits, gives one allowed verdict, main principle, ≥2 fact-based reasons,
strongest objection + answer, and the assumption that would flip the verdict.

| Asset / judge | Source page | Implementation | Verification | Status | Remaining verification |
|---|---|---|---|---|---|
| ASSET 06 Judge A (Kant-inspired) — Duty and Right; books: Groundwork, Metaphysics of Morals, Perpetual Peace; five questions (general rule/universalization without names; treating Daenerys as a person not obstacle; proximity vs private punishment; lawful/public authority after collapse; Grey Worm using the same rule); equal respect, lawful authority; limits: fictional application, no claim of Kant's own verdict | ASSET 06 | `profiles.JUDGES["kant"]`; `prompts.judge_system_prompt`; optional `questions`/`limits_application` schema; `validate_judge` checks five assigned questions; `demo.KANT` | `tests/test_turn04b_refinement.py::test_curated_judges_are_separate_and_philosophically_grounded` (verdict NOT JUSTIFIED; fictional/not claim language; no "would have decided"; questions repeated) | Implemented; synthetic judge covers lens/limits | Live philosophical fidelity unmeasured |
| ASSET 07 Judge B (Mill-inspired) — Harm and Liberty; books: Utilitarianism, On Liberty, Considerations on Representative Government; five questions (likelihood/severity/timing on known facts; short-of-killing options; harms killing may cause; freedom/progress vs fear/one-person power; best general rule when institutions fail); likely results for everyone; limits: no big guessed number, use likelihood words such as likely/unlikely, show factual assumption | ASSET 07 | `profiles.JUDGES["mill"]`; `prompts.py`; `validate_judge`; `demo.MILL` | `tests/test_turn04b_refinement.py` (verdict JUSTIFIED; likely/unlikely likelihood language; assumptions and limits explicit) | Implemented; synthetic judge covers lens/limits | Live philosophical fidelity unmeasured |
| ASSET 08 Judge C (Arendt-inspired) — Power and Responsibility; books: The Human Condition, On Violence, Eichmann in Jerusalem; five questions (shared power vs terror; limited act vs shutting out politics; who could still speak/disagree/forgive/judge; thinking/judging independently vs following Tyrion; shared blame across commander/adviser/soldier/lover/killer); concrete moments; limits: do not use "banality of evil" as label/slogan | ASSET 08 | `profiles.JUDGES["arendt"]`; `prompts.py` (limits guidance and banality guard); `validate.py` rejects "banality of evil" for Judge C; `demo.ARENDT` | `tests/test_turn04b_refinement.py` (verdict NOT JUSTIFIED; no banality of evil; responsibility/concrete moments and questions present); `tests/test_pipeline.py` | Implemented with deterministic phrase guard; synthetic judge covers lens/limits | Live subtle responsibility analysis unmeasured |
| Prompts must not claim to be the historical thinkers or know their own verdict | Assets 06–08 "Limits"; preface "About the judges" | `prompts.py` explicit non-impersonation instructions; curated `limits_application` | `tests/test_turn04b_refinement.py` | Implemented and structurally verified offline | Live model may still overclaim; semantic review required |
| Five assigned questions are available for explicit application | Assets 06–08 "Questions this judge must ask" | `profiles.JUDGES[...]["questions"]`; `prompts.judge_system_prompt` question block; optional structured `questions` field requires all five exact questions in order | `tests/test_turn04b_refinement.py::test_judge_schema_fields_present_and_questions_validated` | Implemented; curated judges apply all five questions | Live model reliable question application unmeasured; ablation deliberately tests prompt variants as research controls |

## 5. Cross-cutting implementation and verification

| Area | Source page / requirement | Implementation | Verification | Status | Remaining verification |
|---|---|---|---|---|---|
| Seven-agent independence and fail-closed review | Preface "Sequence"; TRB-02/03/04 | `tribunal/pipeline.py`; `tribunal/prompts.py` pack review; `tests/test_turn04b_refinement.py` curated client | Full offline pytest; pipeline review tests; curated demo produces assignment reviews and separate verdicts | Implemented and verified offline | Live reviewer accuracy unmeasured |
| Curated synthetic offline demonstration | Not official asset pack text; demonstration aid only | `tribunal/demo.py`; `tribunal/llm.py::make_client("mock")`; `tribunal/pipeline.py` `synthetic_demo` metadata | `tests/test_turn04b_refinement.py`; `tests/test_turn04b_ui_security.py::test_ui_curated_demo_is_labelled_synthetic_and_substantive` | Synthetic demonstration; explicitly labelled prewritten/not live/zero calls | Not live model output; does not establish semantic truth or empirical quality |
| Read-only recorded-trial replay | Operational transparency (not in pack) | `tribunal/recorded.py`; `fixtures/recorded/index.json` (empty default); `fixtures/recorded/README.md`; `tribunal/ui/courtroom.py` | `tests/test_turn04b_refinement.py`; `tests/test_turn04b_ui_security.py` | Implemented; no fixture approved yet, honest unavailable state and import process shown | Requires exercise leader to approve/sanitize a genuinely completed live run |
| Evidence Explorer descriptive titles and citation links | Presentation of ASSET 01 F1–F8 | `tribunal/facts.py::FACT_TITLES`; `ui/dossier.py`, `ui/arguments.py`, `ui/chamber.py`, `ui/components.py` | `tests/test_turn04b_ui_security.py::test_descriptive_fact_titles_preserve_original_text_and_all_citations_link` | Implemented and verified offline | Semantic support remains unverified |
| Research Lab discovery security | Public deployment safety; not pack content | `tribunal/research_sources.py` (approved sources, containment, symlink rejection, size/depth/entry bounds, no absolute paths); `tribunal/recorded.py`; `ui/research.py` | `tests/test_turn04b_ui_security.py::test_research_lab_has_no_unrestricted_directory_input`, `::test_discover_artifacts_enforces_containment_symlinks_and_bounds` | Implemented and verified offline | Requires deployment-level auth/rate limiting/secret-store hardening before public live use |

## 6. Verification boundary and remaining work

- **Offline structural verification** confirms prompt text fidelity to the pack,
  validators, label warnings, the curated synthetic demonstration, read-only recorded replay
  gating, hardened research discovery and UI state behavior. It does **not** prove semantic
  claim support, live model persona/limit compliance or grader accuracy.
- **Live verification** of any provider (real responses, failure/retry behavior, usage/cost
  capture, reviewer accuracy) has not been performed and must be authorized explicitly by the
  operator. The synthetic curated demo runs with `CuratedDemoClient` (`execution_mode: mock`,
  zero provider calls/tokens/cost); `MockClient` remains the lightweight plumbing mock.
- **Remaining verification** items: independent human semantic review of arguments/citations
  against F1–F8; human calibration labels for persona/fact evaluations; an approved and
  sanitized genuinely completed live fixture for recorded replay; live persona/limit
  compliance checks; and public-deployment safeguards (authentication, per-user rate/cost
  limits, cloud secret-store verification). See [requirements traceability](requirements-traceability.md)
  and [Turn 04B verification](verification/turn-04b.md).
