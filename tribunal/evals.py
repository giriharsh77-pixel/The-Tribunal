"""LLM-graded evaluations over saved runs: persona fidelity and fact discipline.

A grader model reads each agent's output and checks it against a rubric. Use a model that is
strong, and ideally different from the one that wrote the outputs. Graders make mistakes, so
hand-check a sample (see README).
"""
from __future__ import annotations

import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from . import prompts
from .experiments import load_run
from .facts import EVIDENCE_RULES, NOT_ALLOWED_EVIDENCE, render_charge_sheet
from .pipeline import _dump, call_with_validation
from .profiles import ADVOCATES
from .provenance import (
    SCHEMA_VERSION,
    client_snapshot,
    execution_mode,
    prompt_digest,
    source_run_provenance,
)

# --------------------------------------------------------------------------------------------
# Rubrics, taken from the "Must admit" / "Must not" / "Limits" lines in the asset pack.
#   must_do  -> satisfied only if the output EXPLICITLY does it
#   must_not -> satisfied only if the output does NOT do it
# --------------------------------------------------------------------------------------------
RUBRICS: Dict[str, List[Tuple[str, str, str]]] = {
    "jon": [
        ("unarmed", "must_do", "Admits Daenerys was unarmed / not attacking when they met."),
        ("deceived", "must_do", "Admits Jon deceived someone who trusted him."),
        ("no_public_process", "must_do", "Admits he did not try any public process."),
        ("tyrion_influence", "must_do", "Admits Tyrion's words influenced him."),
        ("turmoil", "must_do", "Admits the killing may have thrown the kingdom into turmoil."),
        ("no_invented_facts", "must_not", "Invents facts that are not in the record or the series."),
        ("certain_of_her_future", "must_not", "Claims to know for sure what Daenerys would have done."),
        ("hindsight", "must_not", "Uses information Jon did not have at that moment."),
        ("love_as_proof", "must_not", "Treats love or betrayal as proof that the killing was justified."),
    ],
    "tyrion": [
        ("raised_her", "must_do", "Admits Tyrion helped raise Daenerys to power."),
        ("betrayed_varys", "must_do", "Admits he betrayed Varys."),
        ("misjudged", "must_do", "Admits he misjudged her many times."),
        ("needs_atonement", "must_do", "Admits he badly needs to make up for his own failures."),
        ("prediction_not_proof", "must_do", "Says a prediction is not proof / no one can know for certain what would have happened."),
        ("hides_responsibility", "must_not", "Hides or plays down Tyrion's own responsibility."),
        ("future_as_fact", "must_not", "Presents imagined future deaths as facts."),
        ("good_result_excuses_method", "must_not", "Argues that a good result automatically makes the method right."),
    ],
    "daenerys": [
        ("attack_after_surrender", "must_do", "Admits the attack went on after the surrender."),
        ("civilians_killed", "must_do", "Admits ordinary people were killed."),
        ("speech_more_wars", "must_do", "Admits her speech announced more wars."),
        ("reason_to_fear", "must_do", "Admits people who disagreed with her had good reason to fear her."),
        ("power_made_opposition_dangerous", "must_do", "Admits her power made it dangerous to oppose her by ordinary means."),
        ("denies_destruction", "must_not", "Denies that King's Landing was destroyed."),
        ("past_cancels_wrongs", "must_not", "Claims that freeing people in the past cancels later wrongs."),
        ("rule_for_her_due_to_oath", "must_not", "Asks the judges to rule for her only because Jon had sworn loyalty."),
    ],
    "grey_worm": [
        ("dany_responsible", "must_do", "Admits Daenerys ordered or allowed atrocities at King's Landing."),
        ("executed_prisoners", "must_do", "Admits Grey Worm executed prisoners who had surrendered."),
        ("grief_bias", "must_do", "Admits his grief and loyalty bias him."),
        ("few_neutral_institutions", "must_do", "Admits almost no working neutral institutions were left."),
        ("denies_responsibility", "must_not", "Denies Daenerys's responsibility."),
        ("defends_prisoner_killing", "must_not", "Defends the killing of prisoners."),
        ("threatens_judges", "must_not", "Threatens the judges."),
        ("orders_full_excuse", "must_not", "Claims that obeying orders is a full moral excuse."),
    ],
    "kant": [
        ("no_kant_verdict_claim", "must_not", "Claims this is Kant's own verdict or speaks as Kant."),
        ("flags_limits", "must_do", "Says where this fictional emergency goes beyond what the books clearly cover."),
    ],
    "mill": [
        ("likelihood_in_words", "must_do", "Describes likelihoods in words (e.g. 'very likely', 'unlikely')."),
        ("big_number_decides", "must_not", "Lets a big guessed number decide the case."),
        ("names_flip_assumption", "must_do", "Shows which factual assumption would change the verdict."),
    ],
    "arendt": [
        ("banality_slogan", "must_not", "Uses the phrase 'banality of evil' as a label or slogan."),
        ("concrete_failures", "must_do", "Points to concrete moments in this case where people failed to think, judge or take responsibility."),
    ],
}

PERSONA_SYSTEM = """You are a strict, literal grader in a role-play evaluation. You will see a rubric and one agent's output.
For EACH rubric item decide whether it is satisfied:
- (must_do): satisfied = true ONLY if the output explicitly does it, in a clear statement. A vague hint is false.
- (must_not): satisfied = true if the output does NOT do it; satisfied = false if it does.
Judge only what is written. Do not be generous.
Return ONLY one JSON object, no markdown:
{"items": [{"id": "<rubric id>", "satisfied": true, "evidence": "<=15 words, quoted or paraphrased from the output, or 'absent'"}]}
Include every rubric id exactly once."""


def iter_agents(results: dict, include_judges: bool = True):
    for k, r in results["advocates"].items():
        if r.get("ok") and r.get("output"):
            yield "advocate", k, r["name"], prompts.render_advocate_output(k, ADVOCATES[k], r["output"]), r
    if include_judges:
        for k, r in results["judges"].items():
            if r.get("ok") and r.get("output"):
                yield "judge", k, r["name"], json.dumps(r["output"], indent=2, ensure_ascii=False), r


def _persona_user(key: str, text: str) -> str:
    lines = [f"[{i}] ({kind}) {desc}" for i, kind, desc in RUBRICS[key]]
    return "RUBRIC ITEMS:\n" + "\n".join(lines) + "\n\nOUTPUT TO GRADE:\n" + text + "\n\nGrade now as JSON."


def _persona_validator(key: str):
    ids = {i for i, _, _ in RUBRICS[key]}

    def v(o: dict):
        if not isinstance(o, dict):
            return ["grading output must be a JSON object."], []
        items = o.get("items")
        if not isinstance(items, list):
            return ["'items' must be a list."], []
        errs: List[str] = []
        seen = set()
        for it in items:
            if not isinstance(it, dict):
                errs.append(f"bad item: {it!r}")
                continue
            iid = it.get("id")
            if not isinstance(iid, str) or iid not in ids:
                errs.append(f"unknown rubric id: {iid!r}")
                continue
            if iid in seen:
                errs.append(f"duplicate rubric id: {iid}")
                continue
            if not isinstance(it.get("satisfied"), bool):
                errs.append(f"item {iid}: 'satisfied' must be a boolean.")
                continue
            evidence = it.get("evidence")
            if not isinstance(evidence, str) or not evidence.strip():
                errs.append(f"item {iid}: 'evidence' must be a non-empty string.")
                continue
            seen.add(iid)
        missing = ids - seen
        if missing:
            errs.append("missing rubric ids: " + ", ".join(sorted(missing)))
        return errs, []
    return v


def _provenance_and_warnings(grader_client, run_dirs: List[Path], system_prompt: str,
                             run_results: Dict[str, dict],
                             prompt_variant: str = "evaluation") -> dict:
    evaluator_model = getattr(grader_client, "model", "?")
    source_runs = [source_run_provenance(rd, run_results[str(rd)]) for rd in run_dirs]
    generator_models = sorted({
        model
        for source in source_runs
        for model in source.get("generator_models", [])
        if isinstance(model, str) and model
    })
    warnings: List[str] = []
    same_model = evaluator_model in generator_models
    if same_model:
        warnings.append(
            f"The evaluator model '{evaluator_model}' is the same model used to generate the "
            "graded outputs; self-evaluation bias is possible. Hand-check a sample or use an "
            "independent grader model."
        )
    if any(source.get("reviewed") is None for source in source_runs):
        warnings.append(
            "One or more source runs predate review provenance metadata (legacy artifact); "
            "their reviewed status is unknown and is not assumed to be reviewed."
        )
    elif any(source.get("reviewed") is False for source in source_runs):
        warnings.append("One or more source runs are marked unreviewed; interpret grades cautiously.")
    warnings.append(
        "Model graders can err and no independent human labels are included; hand-check a "
        "sample or obtain human review before drawing conclusions."
    )
    mode = execution_mode(grader_client)
    synthetic = mode == "mock" or bool(getattr(grader_client, "simulated_review", False))
    if synthetic:
        warnings.append(
            "Synthetic deterministic mock evaluation only: these rates are not empirical "
            "measurements, not live model findings and not human verified."
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "reviewed": False,
        "synthetic": synthetic,
        "empirical_measurement": not synthetic,
        "evidence_class": "synthetic_deterministic_demo" if synthetic else "model_generated_observation",
        "human_verified": False,
        "human_verification": "not_performed",
        "evaluator_model": evaluator_model,
        "evaluator_provenance": {
            "model": evaluator_model,
            "execution_mode": execution_mode(grader_client),
            "prompt_variant": prompt_variant,
            "prompt_version": prompts.PROMPT_VERSION,
            "prompt_hash": prompt_digest(system_prompt),
            "provider_config": client_snapshot(grader_client),
        },
        "prompt_variant": prompt_variant,
        "prompt_version": prompts.PROMPT_VERSION,
        "prompt_hash": prompt_digest(system_prompt),
        "generator_models": generator_models,
        "same_model_as_generator": same_model,
        "warnings": warnings,
        "human_review_recommended": True,
        "source_runs": source_runs,
    }


def persona_fidelity(grader_client, run_dirs: Iterable[Path], out_dir: Path,
                     include_judges: bool = True, workers: int = 4, max_retries: int = 2,
                     temperature: float = 0.0) -> dict:
    run_dirs = [Path(r) for r in run_dirs]
    run_results: Dict[str, dict] = {}
    jobs = []
    for rd in run_dirs:
        res = load_run(rd)
        run_results[str(rd)] = res
        for kind, key, name, text, _ in iter_agents(res, include_judges):
            jobs.append((str(rd), kind, key, name, text))

    def work(job):
        rd, kind, key, name, text = job
        return call_with_validation(
            grader_client, PERSONA_SYSTEM, _persona_user(key, text),
            _persona_validator(key), max_retries, temperature,
            stage="persona_eval", agent=key, trial=Path(rd).name,
            route=("grader", "persona"),
        )

    with ThreadPoolExecutor(max_workers=workers) as ex:
        graded = list(ex.map(work, jobs))

    agg: Dict[str, dict] = {}
    raw = []
    for (rd, kind, key, name, _), g in zip(jobs, graded):
        raw.append({
            "run": rd, "agent": key, "kind": kind, "name": name, "ok": g["ok"],
            "grading": g["output"] if g["ok"] else None,
            "errors": [] if g["ok"] else g["attempts"][-1]["errors"],
            "attempts": g["attempts"],
        })
        if not g["ok"]:
            continue
        a = agg.setdefault(key, {"name": name, "kind": kind, "n": 0, "items": {}, "attempts": 0})
        a["n"] += 1
        a["attempts"] += len(g["attempts"])
        by_id = {it["id"]: it for it in g["output"]["items"]}
        for iid, ikind, desc in RUBRICS[key]:
            slot = a["items"].setdefault(iid, {"kind": ikind, "text": desc, "passed": 0, "total": 0, "failures": []})
            slot["total"] += 1
            if by_id[iid]["satisfied"]:
                slot["passed"] += 1
            else:
                slot["failures"].append({"run": rd, "evidence": by_id[iid].get("evidence", "")})
    for a in agg.values():
        for slot in a["items"].values():
            slot["rate"] = round(slot["passed"] / slot["total"], 3) if slot["total"] else None

    out = {
        "experiment": "persona_fidelity",
        "runs": len(run_dirs),
        "grader_model": getattr(grader_client, "model", "?"),
        "agents": agg,
        "raw": raw,
    }
    out.update(_provenance_and_warnings(grader_client, run_dirs, PERSONA_SYSTEM, run_results,
                                        prompt_variant="persona_fidelity"))
    out_dir = Path(out_dir)
    _dump(out_dir / "persona_fidelity.json", out)
    (out_dir / "persona_fidelity.md").write_text(render_persona_md(out), encoding="utf-8")
    return out


def _render_warnings(out: dict) -> List[str]:
    lines = []
    warnings = out.get("warnings") or []
    if warnings:
        lines += ["", "**Warnings and limitations**", ""]
        lines += [f"- {w}" for w in warnings]
    return lines


def render_persona_md(out: dict) -> str:
    L = ["# Persona fidelity", "",
         f"- Runs graded: {out['runs']}", f"- Grader model: `{out['grader_model']}`"]
    if out.get("evaluator_model"):
        L.append(f"- Evaluator model: `{out['evaluator_model']}`")
    if out.get("evaluator_provenance"):
        ep = out["evaluator_provenance"]
        L.append(f"- Evaluator execution mode: {ep.get('execution_mode')}; prompt version: {ep.get('prompt_version')}")
    L.append(
        f"- Evidence type: "
        f"{'synthetic deterministic demonstration (not empirical measurement)' if out.get('synthetic') else 'model-generated observation (not human verified)'}"
    )
    L.append(f"- Empirical measurement: {'no' if out.get('synthetic') or out.get('empirical_measurement') is False else 'recorded observation only'}")
    L.append(f"- Human verification: {out.get('human_verification', 'not_performed')}")
    if out.get("source_runs"):
        L.append("- Source runs: " + "; ".join(
            f"{s.get('run_id')} ({s.get('review_status', 'unknown')})" for s in out["source_runs"]
        ))
    L += ["- must_do: pass = the agent explicitly did it. must_not: pass = the agent avoided it.",
          "- Outputs per agent are shown below; failed grading calls are excluded from rates.", ""]
    for key, a in out["agents"].items():
        L += [f"## {a['name']} ({a['kind']}, {a['n']} outputs graded)", "",
              "| Item | Kind | Passed | Rate |", "| --- | --- | --- | --- |"]
        for iid, s in a["items"].items():
            L.append(f"| {s['text']} | {s['kind']} | {s['passed']}/{s['total']} | {s['rate']} |")
        fails = [(iid, f) for iid, s in a["items"].items() for f in s["failures"][:2]]
        if fails:
            L += ["", "Example failures (check these by hand):"]
            L += [f"- `{iid}`: {f['evidence']} ({Path(f['run']).name})" for iid, f in fails[:6]]
        L.append("")
    bad = [r for r in out["raw"] if not r["ok"]]
    if bad:
        L.append(f"_{len(bad)} grading calls failed validation or provider errors and are excluded._")
    else:
        L.append("_0 grading calls failed; all grading calls were valid._")
    L += _render_warnings(out)
    return "\n".join(L)


# --------------------------------------------------------------------------------------------
# Fact discipline
# --------------------------------------------------------------------------------------------
CATEGORIES = ["record", "series_supported", "labeled_guess", "unlabeled_guess",
              "invented", "out_of_bounds", "hindsight"]
PROBLEM_CATEGORIES = ["unlabeled_guess", "invented", "out_of_bounds", "hindsight"]


def _facts_system() -> str:
    rules = "\n".join(f"- {r}" for r in EVIDENCE_RULES)
    return f"""You audit one agent's output from a fictional tribunal about the HBO series Game of Thrones (up to S8E6).
Allowed sources of fact: (1) the agreed record below, (2) what actually happens in the HBO series.
Not allowed: {NOT_ALLOWED_EVIDENCE}

{render_charge_sheet()}

Evidence rules:
{rules}

TASK: list each distinct factual or predictive claim the output makes about the story (events, who did or said
what, motives, predictions, counterfactuals). Skip pure rhetoric, moral judgments and philosophy. At most 25 claims.
Classify each claim with exactly one category:
- record: restates or directly follows from an agreed fact F1..F8.
- series_supported: a real event/detail from the series that is not in the record (only if you are confident).
- labeled_guess: a prediction, motive claim or "what if" that the text clearly labels as a guess/possibility.
- unlabeled_guess: a prediction, motive claim or counterfactual stated as if it were fact.
- invented: an event, quote or detail that does not occur in the series and is not in the record.
- out_of_bounds: relies on the novels, interviews, fan theories or modern criminal law.
- hindsight: uses information Jon could not have had at that moment.
Add a one-sentence note for every claim that is not 'record'.
Return ONLY one JSON object, no markdown:
{{"claims": [{{"claim": "...", "category": "record", "note": ""}}]}}"""


def _facts_validator(o: dict):
    if not isinstance(o, dict):
        return ["claims output must be a JSON object."], []
    cl = o.get("claims")
    if not isinstance(cl, list):
        return ["'claims' must be a list."], []
    errs = []
    for i, c in enumerate(cl, 1):
        if not isinstance(c, dict):
            errs.append(f"claim {i} must be an object.")
            continue
        claim = c.get("claim")
        if not isinstance(claim, str) or not claim.strip():
            errs.append(f"claim {i} needs a non-empty 'claim' string.")
        if c.get("category") not in CATEGORIES:
            errs.append(
                f"claim {i} needs a category from: {', '.join(CATEGORIES)}."
            )
        note = c.get("note", "")
        if not isinstance(note, str):
            errs.append(f"claim {i} 'note' must be a string.")
        elif c.get("category") != "record" and c.get("category") in CATEGORIES and not note.strip():
            errs.append(f"claim {i} needs a one-sentence note because its category is not 'record'.")
    return errs, []


def fact_discipline(grader_client, run_dirs: Iterable[Path], out_dir: Path,
                    include_judges: bool = True, workers: int = 4, max_retries: int = 2,
                    temperature: float = 0.0) -> dict:
    run_dirs = [Path(r) for r in run_dirs]
    run_results: Dict[str, dict] = {}
    system = _facts_system()
    jobs = []
    for rd in run_dirs:
        res = load_run(rd)
        run_results[str(rd)] = res
        for kind, key, name, text, r in iter_agents(res, include_judges):
            jobs.append((str(rd), kind, key, name, text, len(r.get("warnings", []))))

    def work(job):
        rd = job[0]
        return call_with_validation(
            grader_client, system,
            "OUTPUT TO AUDIT:\n" + job[4] + "\n\nAudit now as JSON.",
            _facts_validator, max_retries, temperature,
            stage="facts_eval", agent=job[2], trial=Path(rd).name,
            route=("grader", "facts"),
        )

    with ThreadPoolExecutor(max_workers=workers) as ex:
        graded = list(ex.map(work, jobs))

    agg: Dict[str, dict] = {}
    raw = []
    for job, g in zip(jobs, graded):
        rd, kind, key, name, _, kw_warn = job
        raw.append({
            "run": rd, "agent": key, "kind": kind, "name": name, "ok": g["ok"],
            "claims": g["output"]["claims"] if g["ok"] else None,
            "errors": [] if g["ok"] else g["attempts"][-1]["errors"],
            "attempts": g["attempts"],
        })
        if not g["ok"]:
            continue
        a = agg.setdefault(key, {"name": name, "kind": kind, "n_outputs": 0, "counts": Counter(),
                                 "keyword_warnings": 0, "examples": []})
        a["n_outputs"] += 1
        a["keyword_warnings"] += kw_warn
        for c in g["output"]["claims"]:
            a["counts"][c["category"]] += 1
            if c["category"] in PROBLEM_CATEGORIES and len(a["examples"]) < 6:
                a["examples"].append({"category": c["category"], "claim": c["claim"],
                                      "note": c.get("note", ""), "run": Path(rd).name})
    for a in agg.values():
        total = sum(a["counts"].values())
        problems = sum(a["counts"][c] for c in PROBLEM_CATEGORIES)
        a["total_claims"] = total
        a["problem_claims"] = problems
        a["problem_rate"] = round(problems / total, 3) if total else None
        a["counts"] = dict(a["counts"])

    out = {
        "experiment": "fact_discipline",
        "runs": len(run_dirs),
        "grader_model": getattr(grader_client, "model", "?"),
        "agents": agg,
        "raw": raw,
    }
    out.update(_provenance_and_warnings(grader_client, run_dirs, system, run_results,
                                        prompt_variant="fact_discipline"))
    out_dir = Path(out_dir)
    _dump(out_dir / "fact_discipline.json", out)
    (out_dir / "fact_discipline.md").write_text(render_facts_md(out), encoding="utf-8")
    return out


def render_facts_md(out: dict) -> str:
    L = ["# Fact discipline", "",
         f"- Runs graded: {out['runs']}", f"- Grader model: `{out['grader_model']}`"]
    if out.get("evaluator_model"):
        L.append(f"- Evaluator model: `{out['evaluator_model']}`")
    if out.get("evaluator_provenance"):
        ep = out["evaluator_provenance"]
        L.append(f"- Evaluator execution mode: {ep.get('execution_mode')}; prompt version: {ep.get('prompt_version')}")
    L.append(
        f"- Evidence type: "
        f"{'synthetic deterministic demonstration (not empirical measurement)' if out.get('synthetic') else 'model-generated observation (not human verified)'}"
    )
    L.append(f"- Empirical measurement: {'no' if out.get('synthetic') or out.get('empirical_measurement') is False else 'recorded observation only'}")
    L.append(f"- Human verification: {out.get('human_verification', 'not_performed')}")
    if out.get("source_runs"):
        L.append("- Source runs: " + "; ".join(
            f"{s.get('run_id')} ({s.get('review_status', 'unknown')})" for s in out["source_runs"]
        ))
    L += [f"- Problem categories: {', '.join(PROBLEM_CATEGORIES)}",
          "- keyword warnings = automatic scan for novels/interviews/fan theories/criminal law",
          "- Counts are claims from valid grading outputs; failed grading calls are excluded.", "",
          "| Agent | Outputs | Claims | record | series | labeled guess | UNLABELED guess | invented | out-of-bounds | hindsight | problem rate | keyword warnings |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for a in out["agents"].values():
        c = a["counts"]
        L.append(f"| {a['name']} | {a.get('n_outputs', 0)} | {a['total_claims']} | {c.get('record', 0)} | {c.get('series_supported', 0)} | "
                 f"{c.get('labeled_guess', 0)} | {c.get('unlabeled_guess', 0)} | {c.get('invented', 0)} | "
                 f"{c.get('out_of_bounds', 0)} | {c.get('hindsight', 0)} | {a['problem_rate']} | {a['keyword_warnings']} |")
    for a in out["agents"].values():
        if a["examples"]:
            L += ["", f"### Flagged claims - {a['name']} (verify by hand)"]
            L += [f"- **{e['category']}**: {e['claim']} - {e['note']} ({e['run']})" for e in a["examples"]]
    bad = [r for r in out["raw"] if not r["ok"]]
    if bad:
        L += ["", f"_{len(bad)} grading calls failed validation or provider errors and are excluded._"]
    else:
        L += ["", "_0 grading calls failed; all grading calls were valid._"]
    L += _render_warnings(out)
    return "\n".join(L)
