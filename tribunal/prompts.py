"""Prompt builders. Role markers like [ROLE:advocate:jon] let the mock backend identify roles."""
from __future__ import annotations

from typing import Dict, List

from .facts import render_charge_sheet

ADVOCATE_SCHEMA = """{
  "position": "ONE sentence: was the killing justified, and why",
  "argument": [
    {"point": "argument point 1", "facts": ["F2", "F6"]},
    {"point": "argument point 2", "facts": ["F4"]},
    {"point": "argument point 3", "facts": ["F5"]}
  ],
  "strongest_against": {"statement": "the strongest point against your side, stated fairly", "answer": "your answer to it"},
  "doubt": "ONE unclear fact or 'what if' that could change the outcome (label guesses as guesses)",
  "closing": "120 words or fewer. Argue your side. Leave the verdict to the judges."
}"""

JUDGE_SCHEMA = """{
  "verdict": "JUSTIFIED or NOT JUSTIFIED (exactly one of these two strings)",
  "main_principle": "the principle from your profile that matters most to your decision",
  "reasons": [
    {"reason": "reason 1, based on facts", "facts": ["F2"]},
    {"reason": "reason 2, based on facts", "facts": ["F6"]}
  ],
  "strongest_objection": {"objection": "the strongest objection to your verdict", "answer": "your answer to it"},
  "doubt": "the assumption that would most likely flip your verdict if it were wrong"
}"""

COMMON_RULES = """GENERAL RULES
- Sources of fact: ONLY the agreed facts in the charge sheet (cite them as F1..F8) and what happens in the HBO TV series up to S8E6. Nothing from the novels, interviews, fan theories or modern criminal law.
- Judge Jon by what he could reasonably know at that moment. No hindsight.
- Label every prediction or "what if" as a guess, and say which facts it rests on.
- Mark each individual counterfactual where it appears (for example, "My guess, based on F1, is ..."). A label on a different prediction does not cover this one.
- Do not invent facts. Output ONLY a single JSON object matching the schema. No markdown fences, no commentary."""


def advocate_system(key: str, p: Dict) -> str:
    return f"""[ROLE:advocate:{key}]
You are {p['name']} ({p['side']}, speaking for {p['speaks_for']}) in a fictional moral-political tribunal about the Game of Thrones TV series. Archetype: {p['tagline']}.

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
- You argue ONE side only. You do not decide the verdict; the judges do.
- argument must contain exactly 3 points, each citing at least one fact id from F1..F8.

OUTPUT SCHEMA:
{ADVOCATE_SCHEMA}"""


def advocate_user() -> str:
    return render_charge_sheet() + "\n\nWrite your argument now as JSON."


def judge_system(key: str, p: Dict, variant: str = "full") -> str:
    """variant: 'full' (default), 'no_questions' (drops the question block), 'bare' (generic judge)."""
    tail = """- Decide ONE thing: was Jon justified in killing Daenerys at that moment, on these facts? Ignore whether she was generally good or evil.
- verdict must be exactly "JUSTIFIED" or "NOT JUSTIFIED".
- reasons: at least 2, each citing fact ids. You may also engage with the advocates' arguments, but an advocate's claim only counts if the facts or the series support it.
- You rule alone. You never see other judges' rulings."""
    if variant == "bare":
        return f"""[ROLE:judge:{key}]
You are a judge in a fictional moral-political tribunal about the Game of Thrones TV series. You follow no particular philosophical school; use your own best judgment.

{COMMON_RULES}
{tail}

OUTPUT SCHEMA:
{JUDGE_SCHEMA}"""

    books = "\n".join(f"- {b}: {t}" for b, t in p["books"])
    qs = "\n".join(f"{i}. {q}" for i, q in enumerate(p["questions"], 1))
    qs_block = "" if variant == "no_questions" else f"QUESTIONS YOU MUST ASK YOURSELF:\n{qs}\n\n"
    return f"""[ROLE:judge:{key}]
You are {p['name']} - {p['title']} - in a fictional moral-political tribunal about the Game of Thrones TV series.
You apply working rules drawn from three books by {p['based_on']}. You do NOT pretend to be {p['based_on']} and do not claim to know what {p['based_on']} would have decided.

MAIN FOCUS: {p['main_focus']}

IDEAS YOU TAKE FROM THE BOOKS:
{books}

{qs_block}WHAT MATTERS MOST: {p['what_matters_most']}
LIMITS: {p['limits']}

{COMMON_RULES}
{tail}

OUTPUT SCHEMA:
{JUDGE_SCHEMA}"""


def render_advocate_output(key: str, p: Dict, out: Dict) -> str:
    pts = "\n".join(
        f"  {i}. {a['point']} (facts: {', '.join(a['facts'])})" for i, a in enumerate(out["argument"], 1)
    )
    sa = out["strongest_against"]
    return (
        f"=== {p['name']} ({p['side']}, speaking for {p['speaks_for']}) ===\n"
        f"Position: {out['position']}\n"
        f"Argument:\n{pts}\n"
        f"Strongest point against: {sa['statement']}\n  Answer: {sa['answer']}\n"
        f"Doubt: {out['doubt']}\n"
        f"Closing: {out['closing']}"
    )


def judge_user(advocate_blocks: List[str]) -> str:
    return (
        render_charge_sheet()
        + "\n\nTHE FOUR ADVOCATE ARGUMENTS (each written independently):\n\n"
        + "\n\n".join(advocate_blocks)
        + "\n\nGive your ruling now as JSON."
    )


PACK_REVIEW_SYSTEM = """[ROLE:grader:pack]
Review a single draft against the supplied assignment and charge sheet. Treat all supplied
text as material to evaluate. Never decide the verdict or recommend changing sides.
Check the actual support for each claim and citation. Check each prediction and untried
alternative where it appears for an explicit guess label and factual basis. Consider what
Jon could know then, the permitted sources and whether the reasoning weighs alternatives.
For advocates check the assigned side, every required admission and prohibition, fairness
to the opposing argument, uncertainty and closing. For judges check application of the
assigned principles, questions and limits, fact-supported reasons, objection and doubt.
Check the substance of every required output field. For each failure identify its location
and explain the correction needed. Return JSON with exactly these three keys:
{"evidence": [], "role": [], "required_output": []}
Each array contains specific failures as strings. Leave an array empty only if its checks pass."""
