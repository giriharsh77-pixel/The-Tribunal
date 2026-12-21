"""Human-review calibration templates for evidence/claim support and persona fidelity.

Templates deliberately leave every human field empty. Deterministic or model-generated
evaluations are recorded separately from human labels; agreement metrics are unavailable
until a human actually records labels. No judgments or calibration results are invented.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Optional

from .llm import sanitize_value, sanitize_visible_text
from .provenance import SCHEMA_VERSION, utc_timestamp

HUMAN_FIELDS = (
    "human_label", "human_rationale", "reviewer_id", "adjudication_status",
)


def _claim_label(entry: dict) -> str:
    validity = entry.get("citation_validity")
    if validity == "invalid":
        return "citation_invalid"
    if validity == "uncited":
        return "citation_missing"
    if entry.get("unsupported_claim_candidate"):
        return "needs_semantic_review"
    return "citation_linked_semantic_unverified"


def _base_item(item_id: str, claim: str, evidence_refs) -> dict:
    return {
        "item_id": item_id,
        "claim": claim,
        "evidence_refs": list(evidence_refs) if isinstance(evidence_refs, (list, tuple)) else [],
        "model_evaluation": None,
        "human_label": None,
        "human_rationale": None,
        "reviewer_id": None,
        "adjudication_status": "pending_human_review",
    }


def build_claim_support_template(trace: dict) -> dict:
    trace = trace if isinstance(trace, dict) else {}
    items = []
    argument_entries = trace.get("argument_to_evidence")
    if not isinstance(argument_entries, list):
        argument_entries = []
    for idx, entry in enumerate(argument_entries, 1):
        if not isinstance(entry, dict):
            continue
        item = _base_item(
            f"claim-arg-{idx:03d}",
            str(entry.get("point", "")),
            entry.get("evidence_fact_ids", []),
        )
        item.update({
            "source": "argument",
            "agent": entry.get("agent"),
            "call_id": entry.get("call_id"),
            "model_evaluation": {
                "label": _claim_label(entry),
                "semantic_support": entry.get("semantic_support", "unverified"),
                "citation_validity": entry.get("citation_validity"),
                "deterministic_flags": list(entry.get("deterministic_flags") or []),
                "label_analysis": entry.get("label_analysis"),
                "basis": "deterministic evidence trace heuristic; not semantic truth",
            },
        })
        items.append(item)

    reason_entries = trace.get("judicial_reason_to_evidence")
    if not isinstance(reason_entries, list):
        reason_entries = []
    for idx, entry in enumerate(reason_entries, 1):
        if not isinstance(entry, dict):
            continue
        item = _base_item(
            f"claim-judge-{idx:03d}",
            str(entry.get("reason", "")),
            entry.get("evidence_fact_ids", []),
        )
        item.update({
            "source": "judicial_reason",
            "agent": entry.get("agent"),
            "call_id": entry.get("call_id"),
            "model_evaluation": {
                "label": _claim_label(entry),
                "semantic_support": entry.get("semantic_support", "unverified"),
                "citation_validity": entry.get("citation_validity"),
                "deterministic_flags": list(entry.get("deterministic_flags") or []),
                "label_analysis": entry.get("label_analysis"),
                "basis": "deterministic evidence trace heuristic; not semantic truth",
            },
        })
        items.append(item)

    return sanitize_value({
        "schema_version": SCHEMA_VERSION,
        "template": "claim_support_calibration",
        "kind": "claim_support",
        "trial_id": trace.get("trial_id"),
        "created_at": utc_timestamp(),
        "instructions": (
            "Independently review each claim against its cited agreed facts and the permitted "
            "series record. Record human_label, rationale, reviewer_id and adjudication status; "
            "leave fields empty until a human actually reviews the item."
        ),
        "human_fields": list(HUMAN_FIELDS),
        "items": items,
        "limitations": (
            "Model/deterministic evaluations are not ground truth and semantic support is "
            "unverified. Agreement metrics are unavailable until humans record labels."
        ),
    })


def build_persona_calibration_template(persona: dict) -> dict:
    persona = persona if isinstance(persona, dict) else {}
    items = []
    agents = persona.get("agents") if isinstance(persona.get("agents"), dict) else {}
    for key in sorted(agents):
        record = agents.get(key)
        if not isinstance(record, dict):
            continue
        rubric_items = record.get("items") if isinstance(record.get("items"), dict) else {}
        for rubric_id in sorted(rubric_items):
            slot = rubric_items.get(rubric_id)
            if not isinstance(slot, dict):
                continue
            passed = slot.get("passed", 0)
            total = slot.get("total", 0)
            label = "satisfied" if total and passed == total else (
                "not_satisfied" if total and passed == 0 else "partial_or_pending"
            )
            item = _base_item(
                f"persona-{key}-{rubric_id}",
                str(slot.get("text", rubric_id)),
                [],
            )
            item.update({
                "source": "persona_fidelity",
                "agent": key,
                "agent_name": record.get("name"),
                "rubric_id": rubric_id,
                "rubric_kind": slot.get("kind"),
                "model_evaluation": {
                    "label": label,
                    "passed": passed,
                    "total": total,
                    "rate": slot.get("rate"),
                    "basis": "aggregated grader evaluation; not an independent human judgment",
                },
            })
            items.append(item)
    return sanitize_value({
        "schema_version": SCHEMA_VERSION,
        "template": "persona_fidelity_calibration",
        "kind": "persona_fidelity",
        "runs": persona.get("runs"),
        "grader_model": persona.get("grader_model"),
        "created_at": utc_timestamp(),
        "instructions": (
            "Inspect sampled outputs against each persona rubric item and record an independent "
            "human label, rationale, reviewer id and adjudication status. Human fields remain "
            "empty until review is performed."
        ),
        "human_fields": list(HUMAN_FIELDS),
        "items": items,
        "limitations": (
            "Grader evaluations may be wrong and are not human ground truth. Agreement metrics "
            "are unavailable until human labels are recorded."
        ),
    })


def record_human_review(template: dict, item_id: str, *, human_label,
                        human_rationale: Optional[str] = None,
                        reviewer_id: Optional[str] = None,
                        adjudication_status: str = "adjudicated") -> dict:
    items = template.get("items") if isinstance(template, dict) else None
    if not isinstance(items, list):
        raise ValueError("calibration template has no items list.")
    for item in items:
        if isinstance(item, dict) and item.get("item_id") == item_id:
            item["human_label"] = sanitize_value(human_label)
            item["human_rationale"] = (
                sanitize_visible_text(human_rationale)
                if human_rationale is not None else None
            )
            item["reviewer_id"] = (
                sanitize_visible_text(reviewer_id) if reviewer_id is not None else None
            )
            item["adjudication_status"] = sanitize_visible_text(adjudication_status)
            return item
    raise KeyError(f"Unknown calibration item_id: {item_id}")


def _normalized_label(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value).strip().casefold()


def compute_calibration_metrics(template: dict) -> dict:
    items = template.get("items") if isinstance(template, dict) else None
    items = items if isinstance(items, list) else []
    total = len(items)
    labeled = [
        item for item in items
        if isinstance(item, dict) and item.get("human_label") is not None
    ]
    agreement = 0
    disagreements = []
    for item in labeled:
        evaluation = item.get("model_evaluation")
        predicted = evaluation.get("label") if isinstance(evaluation, dict) else None
        if _normalized_label(item.get("human_label")) == _normalized_label(predicted):
            agreement += 1
        else:
            disagreements.append({
                "item_id": item.get("item_id"),
                "human_label": item.get("human_label"),
                "model_label": predicted,
            })
    available = len(labeled) > 0
    return sanitize_value({
        "kind": template.get("kind") if isinstance(template, dict) else None,
        "available": available,
        "total_items": total,
        "labeled_items": len(labeled),
        "pending_items": total - len(labeled),
        "agreement_count": agreement if available else None,
        "disagreement_count": len(labeled) - agreement if available else None,
        "agreement_rate": (agreement / len(labeled)) if available else None,
        "disagreements": disagreements,
        "note": (
            "Agreement compares recorded human labels with model/deterministic evaluation labels "
            "only; it is not available until humans record labels."
        ),
    })


def _stem(kind: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_]+", "_", str(kind or "calibration").lower()).strip("_")
    return (cleaned or "calibration") + "_calibration"


def _md_cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("|", "\\|")
    return " ".join(text.split())


def write_calibration_template(template: dict, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    kind = template.get("kind") if isinstance(template, dict) else "calibration"
    stem = _stem(kind)
    clean = sanitize_value(template)
    json_path = out_dir / f"{stem}.json"
    json_path.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
    title = {
        "claim_support": "Claim support calibration",
        "persona_fidelity": "Persona fidelity calibration",
    }.get(str(kind), "Human calibration")
    lines = [
        f"# {title} template",
        "",
        f"- Kind: `{kind}`",
        f"- Created: {clean.get('created_at')}",
        f"- Items: {len(clean.get('items') or [])}",
        "",
        "Human review fields are intentionally blank until a reviewer records them.",
        "Model/deterministic evaluations are not ground truth.",
        "",
        "| Item | Claim / rubric | Evidence refs | Model evaluation | Human label | Human rationale | Reviewer | Status |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in clean.get("items") or []:
        if not isinstance(item, dict):
            continue
        evaluation = item.get("model_evaluation")
        eval_label = evaluation.get("label") if isinstance(evaluation, dict) else None
        lines.append(
            "| " + " | ".join([
                _md_cell(item.get("item_id")),
                _md_cell(item.get("claim")),
                _md_cell(", ".join(str(x) for x in item.get("evidence_refs") or [])),
                _md_cell(eval_label),
                _md_cell(item.get("human_label")),
                _md_cell(item.get("human_rationale")),
                _md_cell(item.get("reviewer_id")),
                _md_cell(item.get("adjudication_status")),
            ]) + " |"
        )
    if clean.get("limitations"):
        lines += ["", f"Limitations: {clean['limitations']}"]
    (out_dir / f"{stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path
