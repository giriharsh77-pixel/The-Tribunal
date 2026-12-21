"""Output validators. Each returns (errors, warnings). Errors trigger a retry; warnings are logged."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .facts import FACTS

VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")
CLOSING_MAX_WORDS = 120

# Sources the pack forbids as evidence. A hit is a warning for a human to review, not proof.
OUT_OF_BOUNDS_MARKERS = [
    "a song of ice and fire", "in the books", "in the novel", "in the novels",
    "george r. r. martin", "george r.r. martin", "interview", "fan theory", "fan theories",
    "criminal law", "statute", "legally speaking",
]


def _is_str(x: Any) -> bool:
    return isinstance(x, str) and x.strip() != ""


def _check_fact_list(facts: Any, where: str, errors: List[str]) -> None:
    if not isinstance(facts, list) or not facts:
        errors.append(f"{where}: 'facts' must be a non-empty list of fact ids (F1..F8).")
        return
    for f in facts:
        if f not in FACTS:
            errors.append(f"{where}: unknown fact id {f!r}. Valid ids: {', '.join(FACTS)}.")


def _scan_markers(obj: Any) -> List[str]:
    text = repr(obj).lower()
    return [f"possible out-of-bounds source mentioned: {m!r}" for m in OUT_OF_BOUNDS_MARKERS if m in text]


def validate_advocate(o: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    for k in ("position", "argument", "strongest_against", "doubt", "closing"):
        if k not in o:
            errors.append(f"missing field '{k}'.")
    if errors:
        return errors, []

    if not _is_str(o["position"]):
        errors.append("position must be a non-empty string.")
    elif o["position"].count(". ") + o["position"].count("? ") + o["position"].count("! ") > 0:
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
    return errors, _scan_markers(o)


def validate_judge(o: Dict[str, Any], key: str = "") -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    for k in ("verdict", "main_principle", "reasons", "strongest_objection", "doubt"):
        if k not in o:
            errors.append(f"missing field '{k}'.")
    if errors:
        return errors, []

    if o["verdict"] not in VERDICTS:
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
            _check_fact_list(r.get("facts"), f"reason {i}", errors)

    so = o["strongest_objection"]
    if not isinstance(so, dict) or not _is_str(so.get("objection")) or not _is_str(so.get("answer")):
        errors.append("strongest_objection needs non-empty 'objection' and 'answer'.")
    if not _is_str(o["doubt"]):
        errors.append("doubt must be a non-empty string.")

    if key == "arendt" and "banality of evil" in repr(o).lower():
        errors.append("Judge C must not use the phrase 'banality of evil' as a label or slogan.")
    return errors, _scan_markers(o)
