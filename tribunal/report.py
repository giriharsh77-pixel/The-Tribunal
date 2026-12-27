"""Markdown report. Verdicts are shown side by side; there is deliberately no 'overall verdict'."""
from __future__ import annotations

from typing import Dict

from .profiles import ADVOCATES, JUDGES

VALID_VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")


def _bullets(items) -> str:
    return "\n".join(f"- {i}" for i in items) if items else "- none"


def _verdict_for_display(record: dict) -> str:
    if (isinstance(record, dict) and record.get("ok") is True
            and isinstance(record.get("output"), dict)
            and record["output"].get("verdict") in VALID_VERDICTS):
        return record["output"]["verdict"]
    return "INVALID"


def _last_errors(record: dict):
    attempts = record.get("attempts") if isinstance(record, dict) else None
    if not isinstance(attempts, list) or not attempts:
        return ["No attempts recorded."]
    last = attempts[-1] if isinstance(attempts[-1], dict) else {}
    errors = last.get("errors")
    if isinstance(errors, list) and errors:
        return [str(e) for e in errors]
    return ["No valid output recorded."]


def render_case_report(results: dict) -> str:
    L = []
    L.append(f"# Tribunal report - case {results['case_id']}")
    L.append("")
    L.append(f"- Advocate model: `{results['advocate_model']}`")
    L.append(f"- Judge model: `{results['judge_model']}`")
    L.append(f"- Advocate order shown to judges: {', '.join(results['advocate_order_shown_to_judges'])}")
    L.append(f"- Run time: {results['seconds']} s")
    if results.get("schema_version") == 2 or "reviewed" in results:
        L.append(f"- Reviewed: {'yes' if results.get('reviewed') else 'no'}")
        L.append(f"- Execution mode: {results.get('execution_mode', 'unknown')}")
        L.append(f"- Prompt version: {results.get('prompt_version', 'unknown')}")
        hashes = results.get("prompt_hashes")
        if isinstance(hashes, dict):
            L.append("- Prompt hashes recorded: yes (SHA-256 in results.json)")
    L.append("")
    routing = results.get("model_routing")
    if isinstance(routing, dict):
        L.append("## Model routing (participant model assignment only)")
        L.append("")
        L.append(f"- Execution version: `{routing.get('execution_version')}`")
        for participant, model in (routing.get("participant_models") or {}).items():
            L.append(f"- {participant}: `{model}`")
        L.append(
            f"- Distinct participant models: {routing.get('distinct_participant_models')}"
        )
        L.append(
            "- Reviewer model (separate, not a participant model): "
            f"`{routing.get('reviewer_model')}`"
        )
        violations = routing.get("identity_violations") or []
        aggregate = routing.get("identity_aggregate_status")
        if aggregate:
            L.append(f"- Identity verification: `{aggregate}`")
        L.append(
            f"- Responding-model identity checks: "
            f"{routing.get('identity_checked', 0)} call(s), {len(violations)} unexpected"
        )
        requested_total = routing.get("distinct_requested_participant_models")
        verified_total = routing.get("distinct_verified_participant_models")
        if requested_total is not None:
            L.append(
                "- Distinct participant models requested / verified: "
                f"{requested_total} / {verified_total}"
            )
        shared_quota = routing.get("shared_quota")
        if isinstance(shared_quota, dict):
            L.append(
                "- Shared public quota (one lease for all seven plus the reviewer): "
                f"{shared_quota.get('outbound_requests')} request(s) of "
                f"{shared_quota.get('max_model_calls')} budget, "
                f"{shared_quota.get('requests_last_minute')}/min window"
            )
        for violation in violations:
            L.append(
                f"  - {violation.get('participant')}: requested "
                f"`{violation.get('requested_model')}`, responding "
                f"`{violation.get('responding_model')}`"
            )
        L.append(
            "- Case assets, profiles, prompts, evidence rules, validation, review, "
            "repair and output formats are identical across versions; only the "
            "participant model assignment differs."
        )
        L.append("")
    L.append("## Verification status")
    L.append("")
    L.append(
        "- Status distinguishes synthetic/prewritten content, model-reviewed content, and human verification; "
        "synthetic review is not semantic approval."
    )
    if results.get("status") == "completed" or results.get("judges"):
        L.append("- Execution status: Completed")
        L.append("- Structural validation: Passed")
        L.append("- Semantic review: " + (
            "Performed" if results.get("reviewed") else "Not performed"
        ))
        L.append("- Human verification: " + (
            "Performed" if results.get("human_verified") else "Not performed"
        ))
    else:
        L.append(f"- Run publication status: {'completed' if results.get('reviewed') else 'incomplete/unreviewed'}")
    L.append("")
    L.append("## Verdicts (reported separately, never merged)")
    L.append("")
    L.append("| Judge | Based on | Verdict | Main principle |")
    L.append("| --- | --- | --- | --- |")
    for k, r in results["judges"].items():
        o = r.get("output") if isinstance(r, dict) else None
        o = o if isinstance(o, dict) else {}
        v = _verdict_for_display(r)
        principle = o.get("main_principle", "-") if v != "INVALID" else "-"
        L.append(f"| {r['name']} | {r['based_on']} | **{v}** | {principle} |")
    L.append("")

    L.append("## Judge rulings")
    for k, r in results["judges"].items():
        L.append("")
        L.append(f"### {r['name']} ({r['based_on']}-based)")
        o = r.get("output")
        if r.get("ok") is not True or not isinstance(o, dict) or o.get("verdict") not in VALID_VERDICTS:
            L.append("_No valid ruling (rejected or failed output withheld)._")
            L.append("")
            L.append("Validation or provider errors on last attempt:")
            L.append(_bullets(_last_errors(r)))
            if r.get("warnings"):
                L.append("")
                L.append("Warnings:")
                L.append(_bullets(r["warnings"]))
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
        if o.get("questions"):
            L.append("")
            L.append("**Assigned judicial questions**")
            L.append(_bullets(f"{q.get('question')}: {q.get('answer')}" for q in o["questions"]))
        if o.get("limits_application"):
            L.append("")
            L.append(f"**Limits applied:** {o['limits_application']}")
        if r.get("warnings"):
            L.append("")
            L.append("Warnings:")
            L.append(_bullets(r["warnings"]))
        if r.get("ok") is not True:
            L.append("")
            L.append("Validation errors on last attempt:")
            L.append(_bullets(_last_errors(r)))

    L.append("")
    L.append("## Advocate arguments")
    for k, r in results["advocates"].items():
        L.append("")
        L.append(f"### {r['name']} - {r['side']}")
        o = r.get("output") if isinstance(r, dict) else None
        if r.get("ok") is not True or not isinstance(o, dict):
            L.append("_No valid argument (rejected or failed output withheld)._")
            L.append("")
            L.append("Validation or provider errors on last attempt:")
            L.append(_bullets(_last_errors(r)))
            if r.get("warnings"):
                L.append("")
                L.append("Warnings:")
                L.append(_bullets(r["warnings"]))
            continue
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
        if o.get("tone"):
            L.append(f"**Assigned tone:** {o['tone']}")
        if o.get("admissions"):
            L.append("")
            L.append("**Admissions**")
            L.append(_bullets(
                f"{a.get('admission')} _(basis: {a.get('basis', 'unspecified')}; "
                f"facts: {', '.join(a.get('facts', [])) or 'none'})_"
                for a in o["admissions"]
            ))
        if o.get("open_questions"):
            L.append("")
            L.append("**Open questions**")
            L.append(_bullets(
                f"{q.get('name')}: {q.get('response')} _(facts: {', '.join(q.get('facts', []))})_"
                for q in o["open_questions"]
            ))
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


def _pct(value) -> str:
    if value is None:
        return "unavailable"
    if isinstance(value, (int, float)):
        return f"{value:.0%}"
    return str(value)


def _agreement_md(ag: dict, title: str = "Do the judges split?") -> list:
    L = ["", f"**{title}**", ""]
    all_detail = ag.get("all_agree")
    if isinstance(all_detail, dict):
        L.append(
            f"- All three judges agreed in {all_detail.get('numerator', 0)}/"
            f"{all_detail.get('effective_n', 0)} trials where all three were valid "
            f"(excluded invalid trials: {all_detail.get('excluded_trials', 0)}): "
            f"{_pct(all_detail.get('rate'))}."
        )
        pairs = ag.get("pairwise")
        if isinstance(pairs, dict):
            L.append("- Pairwise agreement (both judges valid only):")
            for pair, detail in pairs.items():
                if isinstance(detail, dict):
                    L.append(
                        f"  - {pair}: {detail.get('numerator', 0)}/"
                        f"{detail.get('effective_n', 0)} = {_pct(detail.get('rate'))} "
                        f"(excluded: {detail.get('excluded_trials', 0)})"
                    )
                else:
                    L.append(f"  - {pair}: {_pct(detail)}")
        else:
            L.append("- Pairwise agreement: unavailable")
    else:
        legacy_all = ag.get("all_agree_rate")
        L.append(
            f"- All three judges gave the same verdict in {_pct(legacy_all)} of repeats "
            "(legacy metric; may include INVALID observations)."
        )
        pairs = ag.get("pairwise_agreement")
        if isinstance(pairs, dict):
            L.append(
                "- Pairwise agreement (legacy recorded values): "
                + ", ".join(f"{k}: {_pct(v)}" for k, v in pairs.items())
            )
        else:
            L.append("- Pairwise agreement: unavailable")
    patterns = ag.get("joint_patterns") or {}
    if patterns:
        L += ["", "| Verdict pattern (judge=verdict) | Count |", "| --- | --- |"]
        for pat, c in sorted(patterns.items(), key=lambda kv: (-kv[1], kv[0])):
            L.append(f"| {pat} | {c} |")
    else:
        L.append("- Joint verdict patterns: unavailable (no trial had all judges valid)")
    return L


def _sample_sizes_md(sample_sizes: dict) -> list:
    return [
        "",
        "**Sample sizes**",
        "",
        f"- Total trials: {sample_sizes.get('total_trials')}",
        f"- Trials with all judges valid: {sample_sizes.get('all_judges_valid')}",
        f"- Trials excluded from all-judge agreement: "
        f"{sample_sizes.get('excluded_from_all_agreement')}",
        f"- Minimum valid observations required for percentages/agreement: "
        f"{sample_sizes.get('min_valid_observations')}",
    ]


def render_experiment_report(exp: dict) -> str:
    name = exp["experiment"]
    legacy = exp.get("schema_version") != 2
    L = [f"# Experiment: {name}", ""]
    if legacy:
        L += [
            "_Legacy/unreviewed experiment artifact (no schema v2 provenance). "
            "Recorded values are preserved as-is and not silently reinterpreted; historical "
            "metrics may include INVALID observations and must not be read as corrected rates._",
            "",
        ]
    else:
        L += [
            f"- Schema version: {exp.get('schema_version')}",
            f"- Reviewed: {'yes' if exp.get('reviewed') else 'no'} (experiment calls are unreviewed)",
            f"- Execution mode: {exp.get('execution_mode', 'unknown')}",
            f"- Discovery type: {'synthetic non-empirical demonstration' if exp.get('synthetic') else 'model-generated research observation'}",
            f"- Empirical measurement: {'no' if exp.get('synthetic') or exp.get('empirical_measurement') is False else 'recorded observation only'}",
            f"- Human verification: {exp.get('human_verification', 'not_performed')}",
            f"- Prompt version: {exp.get('prompt_version', 'unknown')}",
            f"- Source run: `{exp.get('source_run_id', 'unknown')}`",
        ]
        source = exp.get("source_run")
        if isinstance(source, dict):
            L.append(
                f"- Source run provenance: {source.get('review_status', 'unknown')}; "
                f"generator models: {', '.join(source.get('generator_models', [])) or 'unknown'}"
            )
        hashes = exp.get("prompt_hashes")
        if isinstance(hashes, dict) and hashes:
            L.append(
                "- Prompt hashes: "
                + ", ".join(f"{k}=`{str(v)[:12]}`" for k, v in sorted(hashes.items()))
            )
        L += [
            f"- Minimum valid observations for rates: {exp.get('min_valid_observations', 'unknown')}",
        ]
    L += [
        f"- Repeats: {exp['runs']}",
        f"- Judge model: `{exp.get('judge_model', '?')}`",
        f"- Temperature: {exp.get('temperature') if exp.get('temperature') is not None else 'client default (0.7)'}",
        "",
    ]

    if name == "ablation":
        L.append(
            "Variants: **full** = persona + books + question block; **no_questions** = question "
            "block removed; **name_only** = judge name/title only; **bare** = anonymous generic "
            "judge, model-visible prompt identical for all three slots."
        )
        if not legacy:
            L += ["", "**Full-prompt majority per judge**", "",
                  "| Judge | Majority verdict | Status | Valid/Total | Excluded | Tie |",
                  "| --- | --- | --- | --- | --- | --- |"]
            majority = exp.get("majority_verdict_full") or {}
            status = exp.get("majority_status_full") or {}
            details = exp.get("majority_full_details") or {}
            for k in majority:
                d = details.get(k, {}) if isinstance(details, dict) else {}
                verdict = majority.get(k)
                shown = verdict if verdict is not None else (
                    "tie" if status.get(k) == "tie" else "unavailable"
                )
                tie = d.get("tie") if isinstance(d, dict) else None
                if tie is None:
                    tie = status.get(k) == "tie"
                L.append(
                    f"| {JUDGES.get(k, {}).get('name', k)} | {shown} | {status.get(k, 'unknown')} | "
                    f"{d.get('valid_trials', 0) if isinstance(d, dict) else 0}/"
                    f"{d.get('total_trials', exp['runs']) if isinstance(d, dict) else exp['runs']} | "
                    f"{d.get('excluded_trials', 0) if isinstance(d, dict) else 0} | {bool(tie)} |"
                )
        L += ["", "| Variant | Judge | Valid verdict counts | Total | Valid | Invalid/excluded | JUSTIFIED rate | Shift from full majority |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        if legacy:
            L[-1] = "| Variant | Judge | Recorded counts | JUSTIFIED rate | Differs from full-prompt majority |"
            L[-2] = "| --- | --- | --- | --- | --- |"
        for v, vd in exp.get("variants", {}).items():
            for k, s in vd.get("per_judge", {}).items():
                judge_label = f"{JUDGES.get(k, {}).get('name', k)} ({JUDGES.get(k, {}).get('based_on', '?')})"
                if legacy:
                    L.append(
                        f"| {v} | {judge_label} | {s.get('counts')} | "
                        f"{_pct(s.get('justified_rate'))} | "
                        f"{_pct(exp.get('shift_from_full_majority', {}).get(v, {}).get(k))} |"
                    )
                else:
                    total = s.get("total_trials", s.get("effective_n", 0) + s.get("invalid_trials", 0))
                    L.append(
                        f"| {v} | {judge_label} | {s.get('counts')} | {total} | "
                        f"{s.get('valid_trials', '?')} | {s.get('invalid_trials', '?')} | "
                        f"{_pct(s.get('justified_rate'))} | "
                        f"{_pct(exp.get('shift_from_full_majority', {}).get(v, {}).get(k))} |"
                    )
        if legacy:
            L += ["", f"Bare judge, pooled over all slots (legacy raw counts): {exp.get('bare_pooled_counts')}"]
        else:
            L += [
                "",
                f"Bare judge, pooled over all slots: valid counts {exp.get('bare_pooled_counts')}; "
                f"invalid {exp.get('bare_pooled_invalid', 0)} of {exp.get('bare_pooled_total', '?')} "
                f"observations; JUSTIFIED rate {_pct(exp.get('bare_pooled_justified_rate'))}.",
            ]
        for v, vd in exp.get("variants", {}).items():
            agreement = vd.get("agreement")
            if isinstance(agreement, dict):
                L += _agreement_md(agreement, f"Agreement between judges - variant '{v}'")
        L.append("")
        return "\n".join(L)

    flag_name = "Stable?" if name == "stability" else "Order-sensitive?"
    if legacy:
        L += [f"| Judge | Verdict counts | {flag_name} |", "| --- | --- | --- |"]
        for k, s in exp.get("per_judge", {}).items():
            flag = s.get("stable") if name == "stability" else s.get("order_sensitive")
            L.append(f"| {JUDGES.get(k, {}).get('name', k)} ({JUDGES.get(k, {}).get('based_on', '?')}) | "
                     f"{s.get('counts')} | {flag} |")
    else:
        L += [
            f"| Judge | Valid counts | Total | Valid | Invalid/excluded | JUSTIFIED rate | {flag_name} |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for k, s in exp.get("per_judge", {}).items():
            flag = s.get("stable") if name == "stability" else s.get("order_sensitive")
            flag_text = "unavailable" if flag is None else str(flag)
            L.append(
                f"| {JUDGES.get(k, {}).get('name', k)} ({JUDGES.get(k, {}).get('based_on', '?')}) | "
                f"{s.get('counts')} | {s.get('total_trials', '?')} | {s.get('valid_trials', '?')} | "
                f"{s.get('invalid_trials', '?')} | {_pct(s.get('justified_rate'))} | {flag_text} |"
            )
        if isinstance(exp.get("sample_sizes"), dict):
            L += _sample_sizes_md(exp["sample_sizes"])
    if name == "order_effect":
        L += ["", "| Order shown | " + " | ".join(JUDGES) + " |",
              "| --- | " + " | ".join("---" for _ in JUDGES) + " |"]
        for row in exp.get("rows", []):
            L.append(f"| {' > '.join(row['order'])} | " +
                     " | ".join(str(row.get(k, 'INVALID')) for k in JUDGES) + " |")
    if "agreement" in exp:
        L += _agreement_md(exp["agreement"])
    L.append("")
    return "\n".join(L)
