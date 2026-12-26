"""Canonical charge-sheet submission and validation contract."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from .facts import (
    CASE_ID, EVIDENCE_RULES, FACTS, JUDGE_NOTE, NOT_ALLOWED_EVIDENCE,
    OPEN_QUESTIONS, QUESTION, SOURCE, TYPE_OF_JUDGMENT, WHAT_HAPPENED,
)

SCHEMA_VERSION = 1
MAX_UPLOAD_BYTES = 256 * 1024


def official_charge_sheet() -> dict:
    return {
        "case_id": CASE_ID, "source": SOURCE, "defendant": "Jon Snow (Aegon Targaryen)",
        "deceased": "Daenerys Targaryen", "what_happened": WHAT_HAPPENED,
        "question": QUESTION, "allowed_verdicts": ["JUSTIFIED", "NOT JUSTIFIED"],
        "judgment_type": TYPE_OF_JUDGMENT, "facts": dict(FACTS),
        "open_questions": dict(OPEN_QUESTIONS), "judge_note": JUDGE_NOTE,
        "evidence_rules": list(EVIDENCE_RULES), "not_allowed_evidence": NOT_ALLOWED_EVIDENCE,
        "decision_time_restriction": "Judge only what Jon knew then and could sensibly expect next.",
        "schema_version": SCHEMA_VERSION,
    }


def canonical_json(sheet: dict) -> bytes:
    return json.dumps(sheet, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def validate_charge_sheet(value: Any) -> tuple[bool, list[str], dict | None]:
    if not isinstance(value, dict):
        return False, ["Charge sheet must be a JSON object."], None
    official = official_charge_sheet()
    errors = []
    if isinstance(value.get("schema_version"), bool) or value.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version must be integer 1.")
    if set(value) != set(official):
        errors.append("Fields must exactly match the official charge-sheet template.")
    for key in ("case_id", "source", "defendant", "deceased", "what_happened", "question",
                "judgment_type", "not_allowed_evidence", "decision_time_restriction"):
        if not isinstance(value.get(key), str):
            errors.append(f"{key} must be a string.")
    if value.get("case_id") != CASE_ID:
        errors.append(f"case_id must be {CASE_ID}.")
    for key in ("source", "defendant", "deceased", "what_happened", "question", "judgment_type",
                "not_allowed_evidence", "decision_time_restriction"):
        if value.get(key) != official[key]:
            errors.append(f"{key} does not match the official case sheet.")
    if value.get("allowed_verdicts") != official["allowed_verdicts"]:
        errors.append("allowed_verdicts must be JUSTIFIED and NOT JUSTIFIED.")
    for key in ("facts", "open_questions"):
        if not isinstance(value.get(key), dict):
            errors.append(f"{key} must be an object.")
        elif set(value[key]) != set(official[key]):
            errors.append(f"{key} must contain exactly the official identifiers.")
        elif any(value[key].get(item) != official[key].get(item) for item in official[key]):
            errors.append(f"{key} content does not match the official case sheet.")
    if value.get("evidence_rules") != official["evidence_rules"]:
        errors.append("evidence_rules do not match the official restrictions.")
    if value.get("judge_note") != official["judge_note"]:
        errors.append("judge_note does not match the official instruction.")
    return not errors, errors, official if not errors else None


def submission_record(sheet: dict, method: str) -> dict:
    digest = hashlib.sha256(canonical_json(sheet)).hexdigest()
    return {"submission_id": "submission-" + uuid.uuid4().hex[:16], "case_id": CASE_ID,
            "submitted_at": datetime.now(timezone.utc).isoformat(), "input_method": method,
            "validation_status": "valid", "charge_sheet_sha256": digest,
            "schema_version": SCHEMA_VERSION}


def parse_json_no_duplicates(data: str | bytes) -> dict:
    def hook(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = item
        return result
    value = json.loads(data, object_pairs_hook=hook)
    if not isinstance(value, dict):
        raise ValueError("Charge sheet must be a JSON object.")
    return value
