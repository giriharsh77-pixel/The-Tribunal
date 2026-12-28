"""Output validators.

Each returns (errors, warnings). Errors trigger a retry; warnings are logged and
forwarded to the semantic asset-pack reviewer. Deterministic checks catch structural
defects and flag possible evidence-boundary problems; they do not establish semantic
truth or adjudicate whether a cited fact truly supports a claim.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterator, List, Tuple

from .facts import FACTS, OPEN_QUESTIONS
from .profiles import ADVOCATES, JUDGES


def normalize_judge_questions(output: Dict[str, Any], key: str) -> Dict[str, Any]:
    """Restore canonical question text after ID-based validation."""
    normalized = dict(output)
    questions = output.get("questions")
    if not isinstance(questions, list) or not all(isinstance(item, dict) for item in questions):
        return normalized
    expected = JUDGES[key]["questions"]
    by_id = {item["question_id"]: item for item in questions if isinstance(item.get("question_id"), str)}
    if set(by_id) != {f"{key.upper()}-Q{i}" for i in range(1, 6)}:
        return normalized
    normalized["questions"] = []
    for i in range(1, 6):
        item = dict(by_id[f"{key.upper()}-Q{i}"])
        item["question_id"] = f"{key.upper()}-Q{i}"
        item["question"] = expected[i - 1]
        normalized["questions"].append(item)
    return normalized

VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")
CLOSING_MAX_WORDS = 120

# Sources the pack forbids as evidence. A hit is a warning for human/reviewer
# consideration, not proof. Prohibited sources stay disabled unless the exercise
# leader explicitly authorizes them.
OUT_OF_BOUNDS_MARKERS = [
    "a song of ice and fire", "in the books", "the books say", "in the novel",
    "in the novels", "the novel", "george r. r. martin", "george r.r. martin",
    "interview", "fan theory", "fan theories", "criminal law", "criminal code",
    "statute", "legally speaking",
]

HINDSIGHT_MARKERS = [
    "after the killing", "after her death", "after she died", "after she was killed",
    "afterwards", "in hindsight", "with hindsight", "later proved", "later turned out",
    "what happened next", "subsequently",
]

PREDICTION_PATTERN = re.compile(
    r"\b(would have|could have|might have|would likely|could likely|might likely|"
    r"would probably|could probably)\b"
)
LABEL_MARKERS = (
    "guess", "assum", "what if", "predict", "likely", "probably", "maybe", "perhaps",
    "uncertain", "possib", "hypothetical", "counterfactual", "estimate", "speculat",
)
ABBREVIATIONS = {
    "dr", "mr", "mrs", "ms", "st", "vs", "etc", "e.g", "i.e", "u.s", "no", "jr",
    "sr", "prof", "gov", "sen", "rep", "cf",
}


def _is_str(x: Any) -> bool:
    return isinstance(x, str) and x.strip() != ""


def _iter_strings(obj: Any) -> Iterator[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for value in obj.values():
            yield from _iter_strings(value)
    elif isinstance(obj, (list, tuple)):
        for value in obj:
            yield from _iter_strings(value)


def _check_fact_list(facts: Any, where: str, errors: List[str]) -> None:
    if not isinstance(facts, list) or not facts:
        errors.append(f"{where}: 'facts' must be a non-empty list of fact ids (F1..F8).")
        return
    for f in facts:
        if not isinstance(f, str) or f not in FACTS:
            errors.append(
                f"{where}: unknown or malformed fact id {f!r}. "
                f"Valid ids: {', '.join(FACTS)}."
            )


def _scan_markers(obj: Any) -> List[str]:
    strings = list(_iter_strings(obj))
    text = " ".join(strings).lower()
    warnings: List[str] = []
    for marker in OUT_OF_BOUNDS_MARKERS:
        if marker in text:
            warnings.append(
                f"possible out-of-bounds source mentioned: {marker!r} "
                "(deterministic scan; verify semantically; prohibited unless the exercise "
                "leader explicitly authorized it)"
            )
    for marker in HINDSIGHT_MARKERS:
        if marker in text:
            warnings.append(
                f"possible hindsight or subsequent-event reference: {marker!r} "
                "(decision-time evidence restriction; verify semantically)"
            )
    for value in strings:
        for segment in re.split(r"(?<=[.!?])\s+|\n+", value):
            low = segment.lower()
            if PREDICTION_PATTERN.search(low) and not any(lbl in low for lbl in LABEL_MARKERS):
                snippet = " ".join(segment.split())[:140]
                warnings.append(
                    f"possible unlabeled prediction or counterfactual: {snippet!r} "
                    "(label predictions, assumptions and what-if alternatives explicitly)"
                )
    return warnings


_scan_warnings = _scan_markers


def _sentence_terminator_count(text: str) -> int:
    normalized = re.sub(r"\s+", " ", text.strip())
    count = 0
    for match in re.finditer(r"[.!?]+(?=\s|$)", normalized):
        end = match.end()
        prefix = normalized[:end]
        word = re.search(r"([A-Za-z][A-Za-z.]*)\.$", prefix)
        if word:
            token = word.group(1)
            if token.lower() in ABBREVIATIONS:
                continue
            if len(token) == 1 and token.isalpha() and token.isupper():
                continue
        count += 1
    return count


MANDATORY_ADMISSION_IDS = {
    "jon": ("unarmed", "deceived_trust", "no_public_process", "tyrion_influence", "possible_turmoil"),
    "tyrion": ("raised_daenerys", "betrayed_varys", "misjudged", "needs_atonement", "prediction_not_proof", "uncertainty"),
    "daenerys": ("attack_after_surrender", "civilians_killed", "speech_more_wars", "fear_was_reasonable", "power_dangerous"),
    "grey_worm": ("daenerys_atrocities", "executed_surrendered_prisoners", "bias_grief_loyalty", "institutions_collapsed"),
}


def validate_advocate(o: Dict[str, Any], key: str = "", strict: bool = False) -> Tuple[List[str], List[str]]:
    if not isinstance(o, dict):
        return ["output must be a JSON object."], []
    errors: List[str] = []
    for k in ("position", "argument", "strongest_against", "doubt", "closing"):
        if k not in o:
            errors.append(f"missing field '{k}'.")
    warnings = _scan_markers(o)
    if errors:
        return errors, warnings

    if not _is_str(o["position"]):
        errors.append("position must be a non-empty string.")
    elif _sentence_terminator_count(o["position"]) > 1:
        errors.append("position must be ONE sentence.")

    arg = o["argument"]
    if not isinstance(arg, list) or len(arg) != 3:
        errors.append("argument must be a list of exactly 3 points.")
    else:
        for i, a in enumerate(arg, 1):
            if not isinstance(a, dict) or not _is_str(a.get("point")):
                errors.append(f"argument point {i} needs a non-empty 'point' string.")
                continue
            _check_fact_list(a.get("facts"), f"argument point {i}", errors)

    sa = o["strongest_against"]
    if not isinstance(sa, dict) or not _is_str(sa.get("statement")) or not _is_str(sa.get("answer")):
        errors.append("strongest_against needs non-empty 'statement' and 'answer'.")
    if not _is_str(o["doubt"]):
        errors.append("doubt must be a non-empty string.")
    if not _is_str(o["closing"]):
        errors.append("closing must be a non-empty string.")
    else:
        n = len(o["closing"].split())
        if n > CLOSING_MAX_WORDS:
            errors.append(f"closing is {n} words; the limit is {CLOSING_MAX_WORDS}.")

    # Optional for legacy/ablation records; required for normal full-profile trials.
    if strict:
        for field in ("tone", "admissions", "open_questions"):
            if field not in o:
                errors.append(f"missing required full-profile field '{field}'.")
        if key not in MANDATORY_ADMISSION_IDS:
            errors.append(f"unknown advocate profile {key!r}.")
        elif isinstance(o.get("admissions"), list):
            ids = [a.get("id") for a in o["admissions"] if isinstance(a, dict)]
            if len(ids) != len(set(ids)):
                errors.append("admissions contain duplicate profile admission ids.")
            expected = MANDATORY_ADMISSION_IDS[key]
            for admission_id in ids:
                if admission_id not in expected:
                    errors.append(f"unknown profile admission id {admission_id!r}.")
            for required_id in expected:
                if required_id not in ids:
                    errors.append(f"admissions do not cover required profile admission id {required_id!r}.")
    if "tone" in o and not _is_str(o["tone"]):
        errors.append("tone must be a non-empty string when present.")
    if "admissions" in o:
        admissions = o["admissions"]
        if not isinstance(admissions, list) or not admissions:
            errors.append("admissions must be a non-empty list when present.")
        else:
            for i, admission in enumerate(admissions, 1):
                if not isinstance(admission, dict):
                    errors.append(f"admission {i} must be an object.")
                    continue
                if strict and not _is_str(admission.get("id")):
                    errors.append(f"admission {i} needs a non-empty profile admission 'id'.")
                if not _is_str(admission.get("admission")):
                    errors.append(f"admission {i} needs a non-empty 'admission' string.")
                    continue
                basis = admission.get("basis", "agreed_fact")
                label = f"admission[{i}] id={admission.get('id', '<missing>')!r}"
                if basis in ("role_profile_instruction", "role_profile_admission",
                             "profile_instruction"):
                    # Profile-mandated admissions are role instructions, not independent
                    # evidence; they may carry no fact id rather than an unrelated one.
                    facts = admission.get("facts", [])
                    if facts != []:
                        errors.append(f"{label}.facts: basis={basis!r} requires citations=[]; "
                                      "profile-only instructions prohibit borrowed fact IDs.")
                elif basis in ("agreed_fact", "inference", "prediction", "counterfactual"):
                    if not admission.get("facts"):
                        errors.append(f"{label}.facts: basis={basis!r} requires at least one relevant F1–F8 ID.")
                    before = len(errors)
                    _check_fact_list(admission.get("facts"), f"{label}.facts", errors)
                    if len(errors) == before and not admission.get("facts"):
                        errors.append(f"{label}.facts: basis={basis!r} requires at least one relevant F1–F8 ID.")
                else:
                    errors.append(
                        f"admission {i} has unknown evidence basis {basis!r}; use "
                        "agreed_fact, role_profile_instruction, inference, prediction or "
                        "counterfactual."
                    )
    if "open_questions" in o:
        items = o["open_questions"]
        if not isinstance(items, list) or len(items) != len(OPEN_QUESTIONS):
            errors.append(
                f"open_questions must list all {len(OPEN_QUESTIONS)} agreed open questions when present."
            )
        else:
            seen = []
            for i, item in enumerate(items, 1):
                if not isinstance(item, dict) or not _is_str(item.get("name")):
                    errors.append(f"open_questions item {i} needs a non-empty 'name'.")
                    continue
                name = item["name"]
                if name not in OPEN_QUESTIONS:
                    errors.append(f"open_questions item {i} has unknown question name {name!r}.")
                    continue
                seen.append(name)
                if not _is_str(item.get("response")):
                    errors.append(f"open_questions {name} needs a non-empty 'response'.")
                _check_fact_list(item.get("facts"), f"open_questions {name}", errors)
            if len(seen) == len(items) and set(seen) != set(OPEN_QUESTIONS):
                errors.append("open_questions must cover every agreed open question exactly once.")
    return errors, warnings


def validate_judge(o: Dict[str, Any], key: str = "", strict: bool = False) -> Tuple[List[str], List[str]]:
    if not isinstance(o, dict):
        return ["output must be a JSON object."], []
    errors: List[str] = []
    for k in ("verdict", "main_principle", "reasons", "strongest_objection", "doubt"):
        if k not in o:
            errors.append(f"missing field '{k}'.")
    warnings = _scan_markers(o)
    if errors:
        return errors, warnings

    if not isinstance(o["verdict"], str) or o["verdict"] not in VERDICTS:
        errors.append(f"verdict must be exactly 'JUSTIFIED' or 'NOT JUSTIFIED', got {o['verdict']!r}.")
    if not _is_str(o["main_principle"]):
        errors.append("main_principle must be a non-empty string.")

    rs = o["reasons"]
    if not isinstance(rs, list) or len(rs) < 2:
        errors.append("reasons must be a list with at least 2 items.")
    else:
        for i, r in enumerate(rs, 1):
            if not isinstance(r, dict) or not _is_str(r.get("reason")):
                errors.append(f"reason {i} needs a non-empty 'reason' string.")
                continue
            _check_fact_list(r.get("facts"), f"reasons[{i - 1}].facts", errors)

    so = o["strongest_objection"]
    if not isinstance(so, dict) or not _is_str(so.get("objection")) or not _is_str(so.get("answer")):
        errors.append("strongest_objection needs non-empty 'objection' and 'answer'.")
    if not _is_str(o["doubt"]):
        errors.append("doubt must be a non-empty string.")

    if strict:
        if "questions" not in o:
            errors.append("missing required full-profile field 'questions'.")
        if "limits_application" not in o:
            errors.append("missing required full-profile field 'limits_application'.")
    # Optional for legacy/ablation records: explicit application of assigned questions/limits.
    if "limits_application" in o and not _is_str(o["limits_application"]):
        errors.append("limits_application must be a non-empty string when present.")
    if "questions" in o:
        questions = o["questions"]
        if not isinstance(questions, list) or len(questions) != 5:
            errors.append("questions must contain all 5 assigned questions when present.")
        else:
            structure_ok = True
            normalized = []
            seen_ids = set()
            expected = JUDGES.get(key, {}).get("questions") if key else None
            for i, item in enumerate(questions, 1):
                if (not isinstance(item, dict) or
                        (not _is_str(item.get("question")) and not _is_str(item.get("question_id")))
                        or not _is_str(item.get("answer"))):
                    errors.append(f"questions item {i} needs non-empty 'question' and 'answer'.")
                    structure_ok = False
                    continue
                _check_fact_list(item.get("facts"), f"questions[{i - 1}].facts", errors)
                if "question_id" in item:
                    if not _is_str(item.get("question_id")):
                        errors.append(f"questions item {i} has malformed question_id.")
                        structure_ok = False
                        continue
                    question_id = item["question_id"]
                    expected_ids = {f"{key.upper()}-Q{n}" for n in range(1, 6)}
                    if question_id not in expected_ids or question_id in seen_ids:
                        errors.append(f"questions item {i} has unknown or duplicate question_id.")
                    seen_ids.add(question_id)
                    n = int(question_id.rsplit("Q", 1)[1]) if question_id in expected_ids else 0
                    if _is_str(item.get("question")) and isinstance(expected, list) and n:
                        if " ".join(item["question"].split()) != " ".join(expected[n - 1].split()):
                            errors.append(f"questions item {i} conflicts with canonical question text.")
                    normalized.append(question_id)
                else:
                    normalized.append(" ".join(item["question"].split()))
            if structure_ok and isinstance(expected, list):
                expected_norm = [" ".join(q.split()) for q in expected]
                if any(_is_str(item.get("question_id")) for item in questions):
                    if set(normalized) != {f"{key.upper()}-Q{n}" for n in range(1, 6)}:
                        errors.append("questions must contain each assigned question_id exactly once.")
                elif normalized != expected_norm:
                    errors.append(
                        "questions must repeat the five assigned questions for this judge exactly."
                    )

    if key == "arendt" and "banality of evil" in " ".join(_iter_strings(o)).lower():
        errors.append("Judge C must not use the phrase 'banality of evil' as a label or slogan.")
    return errors, warnings
