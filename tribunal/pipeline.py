"""Orchestration: advocates (independent) -> judges (independent). Verdicts are never merged."""
from __future__ import annotations

import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from . import prompts
from .llm import extract_json
from .profiles import ADVOCATES, JUDGES
from .validate import validate_advocate, validate_judge


class PipelineError(RuntimeError):
    pass


def call_with_validation(
    client,
    system: str,
    user: str,
    validator: Callable[[dict], Tuple[List[str], List[str]]],
    max_retries: int = 2,
    temperature: Optional[float] = None,
    review_pack: bool = False,
) -> dict:
    """Call the model, parse JSON, validate. On failure, tell the model what was wrong and retry."""
    attempts = []
    obj = None
    prompt_user = user
    for i in range(max_retries + 1):
        raw = client.complete(system, prompt_user, temperature=temperature)
        try:
            obj = extract_json(raw)
            errors, warnings = validator(obj)
        except Exception as e:  # unparseable or malformed structure
            errors, warnings = [f"could not parse/validate output: {type(e).__name__}: {e}"], []
        attempt = {"attempt": i + 1, "raw": raw, "errors": errors, "warnings": warnings}
        attempts.append(attempt)
        if review_pack and not errors:
            assignment = json.dumps({"assignment": system, "input": user, "draft": obj}, ensure_ascii=False)
            review = call_with_validation(client, prompts.PACK_REVIEW_SYSTEM, assignment,
                                          _validate_review, max_retries, temperature=0.0)
            attempt["pack_review"] = review
            if not review["ok"]:
                errors.append("Could not obtain a valid asset pack review.")
                break
            for category, findings in review["output"].items():
                errors.extend(f"{category}: {finding}" for finding in findings)
        if not errors:
            return {"ok": True, "output": obj, "warnings": warnings, "attempts": attempts}
        prompt_user = (
            user
            + ("\n\nYOUR PREVIOUS DRAFT:\n" + raw if review_pack else "")
            + "\n\nYOUR PREVIOUS ANSWER WAS REJECTED FOR THESE REASONS:\n- "
            + "\n- ".join(errors)
            + "\nReturn a corrected answer as a single JSON object only."
        )
    return {"ok": False, "output": obj, "warnings": [], "attempts": attempts}


def _validate_review(review: dict) -> Tuple[List[str], List[str]]:
    if set(review) != {"evidence", "role", "required_output"}:
        return ["Review must cover evidence, role and required_output."], []
    for category, findings in review.items():
        if not isinstance(findings, list) or not all(isinstance(f, str) and f.strip() for f in findings):
            return [f"{category} must be an array of non-empty findings."], []
    return [], []


def run_advocate(client, key: str, max_retries: int = 2, temperature: Optional[float] = None) -> dict:
    p = ADVOCATES[key]
    res = call_with_validation(
        client, prompts.advocate_system(key, p), prompts.advocate_user(),
        validate_advocate, max_retries, temperature, review_pack=True,
    )
    res.update({"key": key, "name": p["name"], "side": p["side"], "model": getattr(client, "model", "?")})
    return res


def run_judge(
    client, key: str, advocate_blocks: List[str], max_retries: int = 2,
    temperature: Optional[float] = None, variant: str = "full", review_pack: bool = False,
) -> dict:
    p = JUDGES[key]
    res = call_with_validation(
        client, prompts.judge_system(key, p, variant), prompts.judge_user(advocate_blocks),
        lambda o: validate_judge(o, key), max_retries, temperature, review_pack=review_pack,
    )
    res.update({"key": key, "name": f"{p['name']} - {p['title']}", "based_on": p["based_on"],
                "model": getattr(client, "model", "?"), "variant": variant})
    return res


def make_blocks(advocate_results: Dict[str, dict], order: List[str]) -> List[str]:
    return [
        prompts.render_advocate_output(k, ADVOCATES[k], advocate_results[k]["output"]) for k in order
    ]


def run_advocates(client, workers: int = 4, max_retries: int = 2,
                  temperature: Optional[float] = None, out_dir: Optional[Path] = None) -> Dict[str, dict]:
    keys = list(ADVOCATES)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {k: ex.submit(run_advocate, client, k, max_retries, temperature) for k in keys}
        results = {k: f.result() for k, f in futs.items()}
    if out_dir is not None:
        for key, result in results.items():
            _dump(out_dir / "advocates" / f"{key}.json", result)
    bad = [k for k, r in results.items() if not r["ok"]]
    if bad:
        raise PipelineError(
            "Advocate output failed validation after retries for: " + ", ".join(bad)
            + ". Inspect the saved attempts for details."
        )
    return results


def run_judges(client, advocate_results: Dict[str, dict], order: List[str], workers: int = 3,
               max_retries: int = 2, temperature: Optional[float] = None,
               variant: str = "full", review_pack: bool = False) -> Dict[str, dict]:
    """Each judge is a separate, stateless call. No judge ever sees another judge's ruling."""
    blocks = make_blocks(advocate_results, order)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {k: ex.submit(run_judge, client, k, blocks, max_retries, temperature, variant, review_pack) for k in JUDGES}
        return {k: f.result() for k, f in futs.items()}


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def run_case(
    adv_client,
    judge_client,
    out_dir: Path,
    seed: Optional[int] = None,
    shuffle: bool = False,
    max_retries: int = 2,
    adv_temperature: Optional[float] = None,
    judge_temperature: Optional[float] = None,
) -> dict:
    out_dir = Path(out_dir)
    t0 = time.time()
    adv = run_advocates(adv_client, max_retries=max_retries, temperature=adv_temperature, out_dir=out_dir)

    order = list(ADVOCATES)
    if shuffle:
        random.Random(seed).shuffle(order)

    judges = run_judges(judge_client, adv, order, max_retries=max_retries, temperature=judge_temperature, review_pack=True)

    results = {
        "case_id": "TRB-JS-001",
        "seed": seed,
        "advocate_order_shown_to_judges": order,
        "advocate_model": getattr(adv_client, "model", "?"),
        "judge_model": getattr(judge_client, "model", "?"),
        "seconds": round(time.time() - t0, 1),
        "advocates": adv,
        "judges": judges,
        "note": "Verdicts are reported separately and are never merged.",
    }
    for k, r in judges.items():
        _dump(out_dir / "judges" / f"{k}.json", r)
    rejected = [k for k, r in judges.items() if not r["ok"]]
    if rejected:
        raise PipelineError("Judge output failed validation for: " + ", ".join(rejected)
                            + ". Inspect the saved judge attempts.")
    _dump(out_dir / "results.json", results)
    return results
