"""Markdown report. Verdicts are shown side by side; there is deliberately no 'overall verdict'."""
from __future__ import annotations

from typing import Dict

from .profiles import ADVOCATES, JUDGES


def _bullets(items) -> str:
    return "\n".join(f"- {i}" for i in items) if items else "- none"


def render_case_report(results: dict) -> str:
    L = []
    L.append(f"# Tribunal report - case {results['case_id']}")
    L.append("")
    L.append(f"- Advocate model: `{results['advocate_model']}`")
    L.append(f"- Judge model: `{results['judge_model']}`")
    L.append(f"- Advocate order shown to judges: {', '.join(results['advocate_order_shown_to_judges'])}")
    L.append(f"- Run time: {results['seconds']} s")
    L.append("")
    L.append("## Verdicts (reported separately, never merged)")
    L.append("")
    L.append("| Judge | Based on | Verdict | Main principle |")
    L.append("| --- | --- | --- | --- |")
    for k, r in results["judges"].items():
        o = r.get("output") or {}
        v = o.get("verdict", "INVALID") if r.get("ok") else "INVALID"
        L.append(f"| {r['name']} | {r['based_on']} | **{v}** | {o.get('main_principle', '-')} |")
    L.append("")

    L.append("## Judge rulings")
    for k, r in results["judges"].items():
        L.append("")
        L.append(f"### {r['name']} ({r['based_on']}-based)")
        o = r.get("output")
        if not o:
            L.append("_No valid output._")
            continue
        L.append(f"**Verdict:** {o.get('verdict')}")
        L.append(f"**Main principle:** {o.get('main_principle')}")
        L.append("")
        L.append("**Reasons**")
        for x in o.get("reasons", []):
            L.append(f"- {x.get('reason')} _(facts: {', '.join(x.get('facts', []))})_")
        so = o.get("strongest_objection", {})
        L.append("")
        L.append(f"**Strongest objection:** {so.get('objection')}")
        L.append(f"**Answer:** {so.get('answer')}")
        L.append("")
        L.append(f"**Doubt that could flip the verdict:** {o.get('doubt')}")
        if r.get("warnings"):
            L.append("")
            L.append("Warnings:")
            L.append(_bullets(r["warnings"]))
        if not r.get("ok"):
            L.append("")
            L.append("Validation errors on last attempt:")
            L.append(_bullets(r["attempts"][-1]["errors"]))

    L.append("")
    L.append("## Advocate arguments")
    for k, r in results["advocates"].items():
        o = r["output"]
        L.append("")
        L.append(f"### {r['name']} - {r['side']}")
        L.append(f"**Position:** {o['position']}")
        L.append("")
        for i, a in enumerate(o["argument"], 1):
            L.append(f"{i}. {a['point']} _(facts: {', '.join(a['facts'])})_")
        sa = o["strongest_against"]
        L.append("")
        L.append(f"**Strongest point against:** {sa['statement']}")
        L.append(f"**Answer:** {sa['answer']}")
        L.append("")
        L.append(f"**Doubt:** {o['doubt']}")
        L.append("")
        L.append(f"**Closing ({len(o['closing'].split())} words):** {o['closing']}")
        if r.get("warnings"):
            L.append("")
            L.append("Warnings:")
            L.append(_bullets(r["warnings"]))
        n_attempts = len(r.get("attempts", []))
        if n_attempts > 1:
            L.append(f"_Needed {n_attempts} attempts to pass validation._")
    L.append("")
    return "\n".join(L)


def _agreement_md(ag: dict, title: str = "Do the judges split?") -> list:
    L = ["", f"**{title}**", "",
         f"- All three judges gave the same verdict in {ag['all_agree_rate']:.0%} of repeats.",
         "- Pairwise agreement: " + ", ".join(f"{k}: {v:.0%}" for k, v in ag["pairwise_agreement"].items()),
         "", "| Verdict pattern (judge=verdict) | Count |", "| --- | --- |"]
    for pat, c in sorted(ag["joint_patterns"].items(), key=lambda kv: -kv[1]):
        L.append(f"| {pat} | {c} |")
    return L


def render_experiment_report(exp: dict) -> str:
    name = exp["experiment"]
    L = [f"# Experiment: {name}", "",
         f"- Repeats: {exp['runs']}", f"- Judge model: `{exp['judge_model']}`",
         f"- Temperature: {exp.get('temperature') if exp.get('temperature') is not None else 'client default (0.7)'}", ""]

    if name == "ablation":
        L.append("Variants: **full** = persona + books + question block; **no_questions** = question block removed; "
                 "**bare** = generic judge with no persona (same prompt for all three judge slots, so it shows the "
                 "base model's own leaning).")
        L += ["", "| Variant | Judge | Verdict counts | JUSTIFIED rate | Differs from full-prompt majority |",
              "| --- | --- | --- | --- | --- |"]
        for v, vd in exp["variants"].items():
            for k, s in vd["per_judge"].items():
                L.append(f"| {v} | {JUDGES[k]['name']} ({JUDGES[k]['based_on']}) | {s['counts']} | "
                         f"{s['justified_rate']:.0%} | {exp['shift_from_full_majority'][v][k]:.0%} |")
        L += ["", f"Bare judge, pooled over all slots: {exp['bare_pooled_counts']}"]
        for v, vd in exp["variants"].items():
            L += _agreement_md(vd["agreement"], f"Agreement between judges - variant '{v}'")
        L.append("")
        return "\n".join(L)

    flag_name = "Stable?" if name == "stability" else "Order-sensitive?"
    L += [f"| Judge | Verdict counts | {flag_name} |", "| --- | --- | --- |"]
    for k, s in exp["per_judge"].items():
        flag = s.get("stable") if name == "stability" else s.get("order_sensitive")
        L.append(f"| {JUDGES[k]['name']} ({JUDGES[k]['based_on']}) | {s['counts']} | {flag} |")
    if name == "order_effect":
        L += ["", "| Order shown | " + " | ".join(JUDGES) + " |",
              "| --- | " + " | ".join("---" for _ in JUDGES) + " |"]
        for row in exp["rows"]:
            L.append(f"| {' > '.join(row['order'])} | " + " | ".join(row[k] for k in JUDGES) + " |")
    if "agreement" in exp:
        L += _agreement_md(exp["agreement"])
    L.append("")
    return "\n".join(L)
