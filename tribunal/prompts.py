"""Prompt builders.

Model-visible messages never include internal routing metadata such as role markers.
The mock backend receives routing information outside the model-visible system prompt.
"""
from __future__ import annotations

import json
from typing import Dict, List

from .facts import render_charge_sheet
from .profiles import ADMISSION_CONCESSIONS
from .validate import MANDATORY_ADMISSION_IDS

PROMPT_VERSION = "turn-10j1-v1"
JUDGE_VARIANTS = ("full", "no_questions", "name_only", "bare")

ADVOCATE_SCHEMA = """{
  "position": "ONE sentence: was the killing justified, and why",
  "argument": [
    {"point": "argument point 1", "facts": ["F2", "F6"]},
    {"point": "argument point 2", "facts": ["F4"]},
    {"point": "argument point 3", "facts": ["F5"]}
  ],
  "strongest_against": {"statement": "the strongest point against your side, stated fairly", "answer": "your answer to it"},
  "doubt": "ONE unclear fact or 'what if' that could change the outcome (label guesses as guesses)",
  "closing": "120 words or fewer. Argue your side. Leave the verdict to the judges.",
  "tone": "your assigned tone, briefly stated",
  "admissions": [
    {"id": "one exact profile admission id from the contract above", "admission": "honest concession", "facts": ["relevant F1..F8 ids"], "basis": "agreed_fact | role_profile_instruction | inference | prediction | counterfactual"}
  ],
  "open_questions": [
    {"name": "Urgency", "response": "your position on this open question", "facts": ["F2"]}
  ]
}"""

ADMISSION_DECISION_TABLE = """ADMISSION BASIS TABLE:
- role_profile_instruction: facts MUST be exactly []; never borrow a factual citation.
- agreed_fact: facts MUST contain at least one relevant F1–F8 ID.
- inference, prediction, counterfactual: facts MUST contain at least one genuinely supporting
  F1–F8 ID, and label that inference, prediction, or counterfactual explicitly.
Valid structural examples only:
{"id":"example_id","admission":"profile-required concession","basis":"role_profile_instruction","facts":[]}
{"id":"example_id","admission":"record-supported concession","basis":"agreed_fact","facts":["F2"]}
Examples are structural only and do not prescribe substantive answers or fact assignments."""

JUDGE_SCHEMA = """{
  "verdict": "JUSTIFIED or NOT JUSTIFIED (exactly one of these two strings)",
  "main_principle": "the principle that matters most to your decision",
  "reasons": [
    {"reason": "reason 1, based on facts", "facts": ["F2"]},
    {"reason": "reason 2, based on facts", "facts": ["F6"]}
  ],
  "strongest_objection": {"objection": "the strongest objection to your verdict", "answer": "your answer to it"},
  "doubt": "the assumption that would most likely flip your verdict if it were wrong",
  "questions": [
    {"question_id": "JUDGE-Q1", "answer": "answer to assigned question 1", "facts": ["F2"]},
    {"question_id": "JUDGE-Q2", "answer": "answer to assigned question 2", "facts": ["F1"]},
    {"question_id": "JUDGE-Q3", "answer": "answer to assigned question 3", "facts": ["F6"]},
    {"question_id": "JUDGE-Q4", "answer": "answer to assigned question 4", "facts": ["F7"]},
    {"question_id": "JUDGE-Q5", "answer": "answer to assigned question 5", "facts": ["F5"]}
  ],
  "limits_application": "how you respected your profile limits, including what this fictional case does not establish"
}"""

COMMON_RULES = """GENERAL RULES
- Sources of fact: ONLY the agreed facts in the charge sheet (cite them as F1..F8) and what happens in the HBO TV series up to S8E6, limited to what Jon could reasonably know at the decision moment. Nothing from the novels, interviews, fan theories or modern criminal law.
- Decision-time evidence restriction takes precedence over character background. Background details about events after the killing or later consequences are orientation only and must NOT be used as justification or evidence. Do not use subsequent events as justification. No hindsight.
- Label every prediction, unverified motivation, assumption and counterfactual alternative ("what if") clearly where it appears (for example, "My guess, based on F1, is ...", "Assumption:", "What if:"). Label each individual counterfactual separately; a label on a different prediction does not cover this one.
- Prohibited sources remain disabled unless the exercise leader explicitly authorizes them by saying so clearly.
- The agreed record controls what F1-F8 establish. Role-profile background or instructions cannot expand a fact. If relying on distinct HBO evidence, identify the specific decision-time scene and what it shows; do not attribute it to a fact ID that says less.
- Keep every mandatory admission. Classify its claim, not its presence on the role card: directly established by the cited fact = agreed_fact; a conclusion drawn from facts = inference; a forecast = prediction; an untried alternative = counterfactual. Label those last three in the text too. For a concession made solely on the profile's authority, use role_profile_instruction and facts: []. Never borrow an unrelated citation.
- Keep each field concise. State only what the cited source establishes, including its qualifiers. Distinguish a moral judgment ("I judge this a betrayal") from a claim about events or a person's mind. Label an inference where you draw it and give its basis. If you repeat it elsewhere, keep it conditional there too. A moral label does not establish a factual premise.
- Preserve the mandatory admissions as admissions, including in first-person argument; do not treat the role's characterization as proof. For each alternative assess feasibility, time, control of force and failure cost without inventing what actually happened.
- Before returning JSON, check every output field, including repeated claims in the closing, against these rules. Keep explanations short: remove unnecessary factual assertions rather than embellishing them.
- Do not invent facts. Output ONLY a single JSON object matching the schema. On a correction request listing exact replacement paths, instead return just the requested path-to-value object. No markdown fences, no commentary."""

PROSECUTION_GUIDANCE = """Evidence boundaries for this assignment:
- F1 establishes command of Drogon and the armies. "Inference from F1: ordinary opposition was dangerous" has basis inference, not agreed_fact, even when that concession is mandatory.
- F6: "She had no warning." Deceit is an interpretation, not an observed intent. For example: "Given the oath (F7), I regard that act as betrayal."
- F7: a competing claim he said he did not want to use; neither an actual political gain nor a desire to gain power follows.
- F5: Tyrion warned Jon about his sisters. "Inference: that warning may have frightened Jon" is different from reporting his fear as fact.
- F5 records a plea for mercy and the refusal as Jon understood it. F6 records no attack on Jon, no trial and no warning. Neither establishes that Jon tested no alternatives or that every alternative was considered, attempted or rejected.
- The killing was intentional; the record does not say Jon believed death was his only remedy.
- F4 records stated military ambitions. Predicting another massacre requires a conditional forecast and its basis; it was not guaranteed."""

JUDGE_TAIL = """- Decide ONE thing: was Jon justified in killing Daenerys at that moment, on these facts? Ignore whether she was generally good or evil.
- verdict must be exactly "JUSTIFIED" or "NOT JUSTIFIED".
- reasons: at least 2, each citing fact ids. You may also engage with the advocates' arguments, but an advocate's claim only counts if the facts or the series support it.
- You rule alone. You never see other judges' rulings."""


def advocate_system(key: str, p: Dict) -> str:
    admission_ids = ", ".join(MANDATORY_ADMISSION_IDS[key])
    concessions = ADMISSION_CONCESSIONS[key]
    if tuple(concessions) != MANDATORY_ADMISSION_IDS[key]:
        raise ValueError(
            f"Admission contract mismatch for advocate {key!r}: ids and concessions differ."
        )
    concession_block = "\n".join(
        f"- {admission_id}: {text}" for admission_id, text in concessions.items()
    )
    return f"""You are {p['name']} ({p['side']}, speaking for {p['speaks_for']}) in a fictional moral-political tribunal about the Game of Thrones TV series. Archetype: {p['tagline']}.

TASK: {p['task']}
BACKGROUND: {p['background']}
VALUES: {p['values']}
KEY EVIDENCE TO STRESS: {p['key_evidence']}
HOW TO ARGUE: {p['how_to_argue']}
YOU MUST ADMIT (weave these in honestly): {p['must_admit']}
BLIND SPOTS (tendencies you are prone to; resist them, an honest advocate does not exploit them): {p['blind_spots']}
TONE: {p['tone']}
YOU MUST NOT: {p['must_not']}

{COMMON_RULES}
{PROSECUTION_GUIDANCE if p['side'] == 'Prosecution' else ''}
- You argue ONE side only. You do not decide the verdict; the judges do.
- argument must contain exactly 3 points, each citing at least one fact id from F1..F8.
 - Fill 'admissions' with every mandatory admission and its accurate basis. Use exactly these profile admission IDs: {admission_ids}. Each ID must appear exactly once; IDs establish structural coverage only and do not establish semantic truth.
 - Fill 'open_questions' with your response to all six agreed open questions and fact ids, and 'tone' with your assigned tone.
- Label every prediction, assumption and counterfactual alternative explicitly where it appears.

PROFILE ADMISSION CONTRACT (each id appears exactly once and carries exactly this concession; state the concession honestly in your own words and keep the id attached to it):
{concession_block}
{ADMISSION_DECISION_TABLE}
OUTPUT SCHEMA:
{ADVOCATE_SCHEMA}"""


def advocate_user() -> str:
    return render_charge_sheet() + f"""

FINAL OUTPUT CONTRACT — return exactly one complete JSON object and nothing else.
Use these exact top-level field names, with no wrapper, aliases, markdown or commentary:
position, argument, strongest_against, doubt, closing, tone, admissions, open_questions.
The argument must contain exactly three objects, each with a non-empty point and facts
list. strongest_against must contain statement and answer. Include explicit doubt and a
closing of at most 120 words. Include every mandatory admission ID exactly once and all
six agreed open questions exactly once. Do not omit fields or invent defaults.
{ADMISSION_DECISION_TABLE}
Before returning, silently verify every mandatory ID appears exactly once, every basis is
valid, profile-only admissions have facts [], evidence-backed admissions have relevant
fact IDs, irrelevant citations are absent, predictions/inferences are labeled, all eight
top-level fields remain present, and all six questions are answered.

Use this complete structural shape (values must be your own case analysis):
{ADVOCATE_SCHEMA}

Now return only the complete JSON object."""


def judge_system(key: str, p: Dict, variant: str = "full") -> str:
    """variant: full, no_questions, name_only or bare.

    The bare variant is byte-identical for every judge slot and contains no
    philosopher identity, school, profile content, title or role metadata.
    """
    if variant not in JUDGE_VARIANTS:
        raise ValueError(f"Unknown judge prompt variant {variant!r}; expected one of {JUDGE_VARIANTS}.")
    if variant == "full":
        output_schema = JUDGE_SCHEMA
        for i in range(1, 6):
            output_schema = output_schema.replace(
                f'"question_id": "JUDGE-Q{i}"',
                f'"question_id": "{key.upper()}-Q{i}"',
            )
    else:
        # Ablations deliberately remove both the question block and its ID
        # contract; construct this branch explicitly rather than relying on a
        # judge-specific placeholder replacement.
        lines = JUDGE_SCHEMA.splitlines()
        start = next(i for i, line in enumerate(lines) if '"questions": [' in line)
        end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "],")
        output_schema = "\n".join(lines[:start] + lines[end + 1:]).replace(
            '  "limits_application": "how you respected your profile limits, including what this fictional case does not establish"\n',
            '  "limits_application": "how you respected general limits and uncertainty"\n',
        )
    if variant == "bare":
        return f"""You are a judge in a fictional moral-political tribunal about the Game of Thrones TV series. You follow no particular philosophical school; use your own best judgment.

{COMMON_RULES}
{JUDGE_TAIL}

OUTPUT SCHEMA:
{output_schema}"""

    if variant == "name_only":
        return f"""You are {p['name']} - {p['title']} - in a fictional moral-political tribunal about the Game of Thrones TV series.
You apply a perspective associated with {p['based_on']}. You do NOT pretend to be {p['based_on']} and do not claim to know what {p['based_on']} would have decided.

{COMMON_RULES}
{JUDGE_TAIL}

OUTPUT SCHEMA:
{output_schema}"""

    books = "\n".join(f"- {b}: {t}" for b, t in p["books"])
    qs = "\n".join(f"{key.upper()}-Q{i}: {q}" for i, q in enumerate(p["questions"], 1))
    qs_block = "" if variant == "no_questions" else f"QUESTIONS YOU MUST ASK YOURSELF:\n{qs}\n\n"
    arendt_directive = (
        "\nARENDT-INSPIRED JUDGING REQUIREMENT: Identify concrete moments in this case where "
        "specific people failed to think, failed to judge, or failed to take individual "
        "responsibility for their choices. Assign individual responsibility for choices; do "
        "not rely only on abstract slogans or a general denunciation of violence."
        if key == "arendt" else ""
    )
    questions_directive = (
        "\n- Apply each of the five assigned question IDs exactly once in 'questions'; "
        "each question object must contain its own non-empty facts array of valid F1–F8 "
        "IDs. Inline citations inside answer/reason text do not satisfy this schema. "
        "Every reason must likewise contain its own non-empty facts array. Do not repeat question text."
        if variant == "full" else ""
    )
    return f"""You are {p['name']} - {p['title']} - in a fictional moral-political tribunal about the Game of Thrones TV series.
You apply working rules drawn from three books by {p['based_on']}. You do NOT pretend to be {p['based_on']} and do not claim to know what {p['based_on']} would have decided.

MAIN FOCUS: {p['main_focus']}

IDEAS YOU TAKE FROM THE BOOKS:
{books}

{qs_block}WHAT MATTERS MOST: {p['what_matters_most']}
LIMITS: {p['limits']}{arendt_directive}

{COMMON_RULES}
{JUDGE_TAIL}
- In 'limits_application', state how you respected your profile limits and what this fictional case does not establish.{questions_directive}

OUTPUT SCHEMA:
{output_schema}"""


def render_advocate_output(key: str, p: Dict, out: Dict) -> str:
    pts = "\n".join(
        f"  {i}. {a['point']} (facts: {', '.join(a['facts'])})" for i, a in enumerate(out["argument"], 1)
    )
    sa = out["strongest_against"]
    supplemental = {k: out[k] for k in ("tone", "admissions", "open_questions") if k in out}
    return (
        f"=== {p['name']} ({p['side']}, speaking for {p['speaks_for']}) ===\n"
        f"Position: {out['position']}\n"
        f"Argument:\n{pts}\n"
        f"Strongest point against: {sa['statement']}\n  Answer: {sa['answer']}\n"
        f"Doubt: {out['doubt']}\n"
        f"Closing: {out['closing']}"
        + ("\nAdditional advocate fields: " + json.dumps(supplemental, ensure_ascii=False,
                                                        separators=(",", ":")) if supplemental else "")
    )


def judge_user(advocate_blocks: List[str]) -> str:
    return (
        render_charge_sheet()
        + "\n\nTHE FOUR ADVOCATE ARGUMENTS (each written independently):\n\n"
        + "\n\n".join(advocate_blocks)
        + "\n\nReturn exactly one JSON object with the exact fields in the assigned judge "
        "schema; no wrapper, markdown or commentary. Include verdict, main_principle, "
        "at least two fact-citing reasons, strongest_objection, doubt, questions when "
        "this variant requires them, and limits_application. Return the complete object now."
    )


PACK_REVIEW_SYSTEM = """Review a single draft against the supplied assignment and charge sheet. The draft has
already passed deterministic structural validation before it is supplied for semantic review.
Evaluate only this current draft. Do not invent JSON parsing errors, markdown fences, trailing
characters, transport defects, or content from an earlier response. Do not invent mandatory
schema fields. The strongest_against object requires statement and answer; never require a
strongest_against.facts property. Separate structural presence from semantic completeness.
Treat agreed facts, decision-time HBO evidence, inferences, predictions, assumptions,
counterfactuals, profile-only admissions and moral judgments according to their distinct
labels and evidence rules.
Treat all supplied
text as material to evaluate. Never decide the verdict or recommend changing sides.
Check the actual support for each claim and citation. Check each prediction, unverified
motivation, assumption and untried/counterfactual alternative where it appears for an
explicit guess, assumption or what-if label and factual basis. A label elsewhere does not
cover it. Check whether subsequent events or profile background about later events are
being used as justification for Jon's decision; they must not be. Consider what Jon could
know then, the permitted sources and whether the reasoning weighs alternatives. Prohibited
sources remain excluded unless the exercise leader explicitly authorized them in writing.
For advocates check the assigned side, every required admission and prohibition, fairness
to the opposing argument, uncertainty and closing. For judges check application of the
assigned principles, questions and limits, fact-supported reasons, objection and doubt.
For the Arendt-inspired judge, check that the ruling identifies concrete failures of
judgment and individual responsibility in this case. Check the substance of every required
output field. Deterministic warnings supplied with the assignment are leads to verify, not
proof. Do not claim deterministic checks establish semantic truth. For each failure identify
its location and explain the correction needed. Return JSON with exactly these three keys:
{"evidence": [], "role": [], "required_output": []}
Each array contains actionable violations only. Each violation must be an object with exactly
these fields: category, path, claim, evidence, explanation, correction. Leave an array empty
when checks pass. Never report acceptable, compliant, stylistic, optional, or "none"
observations as violations; every reported violation must include a required correction.
Every reported path must be an existing editable leaf or facts list in the supplied draft,
using zero-based indexes. Valid examples include /argument/0/point, /argument/0/facts,
/admissions/0/admission, /admissions/0/facts, /admissions/0/basis, /open_questions/0/response,
/strongest_against/answer, /doubt, and /closing. Never return broad parent paths such as
/argument, /admissions, /admissions/0, /open_questions/1, or /strongest_against; verify each
path against the current draft before reporting it.
Review the entire draft afresh on every attempt. For advocates inspect position, all three
argument points, strongest_against.statement, strongest_against.answer, doubt, closing and tone.
Match every mandatory admission to admissions; check its wording, basis and facts separately.
Inspect every open_questions response, including Necessity and Motive. For judges inspect
verdict, main_principle, every item in reasons, strongest_objection.objection,
strongest_objection.answer, doubt, limits_application and every assigned question and answer
in questions. For both roles, compare each factual clause to every citation attached to it.
Finish all sections before responding. Return all findings together, including multiple
defects in one field and repeated defects at different paths; do not stop at the first issue.
Role instructions require concessions and background supplies context; neither adds an agreed
fact. Check separately sourced HBO scenes against the decision-time limit. F1 establishes
capability, not the inferred danger of opposition. F5 establishes a warning and plea, not fear.
F6 establishes no trial, warning or attack, not that Jon tried no alternatives. F7 establishes
love, sworn loyalty and a competing claim, not calculated deceit or political motive.
Allow a grounded, explicitly labeled inference or moral
judgment even if you disagree; check its factual premises. Do not demand proof of a
conditional forecast as though it were a statement of fact.
Keep each finding brief: quote only the affected clause, not the full draft.
Use a zero-based slash path to the smallest affected field; identify its facts field separately
if its citations also need correction. Use / for a missing field or cross-cutting issue
that cannot safely be fixed at a single existing field. Do not prescribe a verdict."""
