"""Orchestration: advocates (independent) -> judges (independent). Verdicts are never merged."""
from __future__ import annotations

import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from . import prompts
from .llm import LLMError, extract_json, invoke_client, sanitize_error_text
from .profiles import ADVOCATES, JUDGES
from .provenance import (
    SCHEMA_VERSION,
    client_snapshot,
    execution_mode,
    judge_prompt_hashes,
    prompt_digest,
    utc_timestamp,
)
from .validate import validate_advocate, validate_judge


class PipelineError(RuntimeError):
    pass


def _validate_retry_count(max_retries: int) -> None:
    if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
        raise ValueError("max_retries must be an integer >= 0.")


def _error_category(exc: BaseException) -> str:
    if isinstance(exc, LLMError):
        raw = getattr(exc, "category", None) or "provider_error"
        cleaned = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in str(raw).lower())
        cleaned = cleaned.strip("_")
        return cleaned[:60] or "provider_error"
    return "provider_error"


def _attempt_base(attempt_no: int, *, stage: str, agent: Optional[str],
                  trial: Optional[str], timestamp: str) -> dict:
    return {
        "attempt": attempt_no,
        "agent": agent,
        "trial": trial,
        "stage": stage,
        "timestamp": timestamp,
    }


def call_with_validation(
    client,
    system: str,
    user: str,
    validator: Callable[[dict], Tuple[List[str], List[str]]],
    max_retries: int = 2,
    temperature: Optional[float] = None,
    review_pack: bool = False,
    *,
    stage: str = "model_call",
    agent: Optional[str] = None,
    trial: Optional[str] = None,
    route: Optional[Tuple[str, str]] = None,
) -> dict:
    """Call the model, parse JSON, validate, and persist every attempt.

    Provider errors are retried and recorded with only a sanitized category. Raw
    provider error messages are never persisted because they may contain keys,
    headers, prompts or response bodies.
    """
    _validate_retry_count(max_retries)
    attempts: List[dict] = []
    obj = None
    prompt_user = user
    last_warnings: List[str] = []

    for i in range(max_retries + 1):
        has_more = i < max_retries
        timestamp = utc_timestamp()
        attempt_no = i + 1

        provider_exc: Optional[BaseException] = None
        raw = None
        try:
            raw = invoke_client(client, route, system, prompt_user, temperature=temperature)
        except Exception as exc:  # provider/transport failure
            provider_exc = exc

        if provider_exc is not None:
            category = _error_category(provider_exc)
            attempt = _attempt_base(attempt_no, stage=stage, agent=agent, trial=trial,
                                    timestamp=timestamp)
            attempt.update({
                "raw": None,
                "errors": [
                    f"provider error during {stage}: {category}; details redacted."
                ],
                "warnings": [],
                "error_category": category,
                "validation_outcome": "provider_error",
                "retry_status": "retry_scheduled" if has_more else "exhausted",
            })
            attempts.append(attempt)
            if has_more:
                continue
            break

        raw_text = raw if isinstance(raw, str) else str(raw)
        try:
            obj = extract_json(raw_text)
            errors, warnings = validator(obj)
        except Exception as exc:  # unparseable or malformed structure
            errors = [
                f"could not parse/validate output: {type(exc).__name__}: "
                f"{sanitize_error_text(str(exc), limit=240)}"
            ]
            warnings = []
        last_warnings = warnings

        attempt = _attempt_base(attempt_no, stage=stage, agent=agent, trial=trial,
                                timestamp=timestamp)
        attempt.update({
            "raw": raw_text,
            "errors": errors,
            "warnings": warnings,
            "error_category": None,
            "validation_outcome": "validation_failed" if errors else "validated",
            "retry_status": "retry_scheduled" if errors and has_more else
                            ("exhausted" if errors else "accepted"),
        })
        attempts.append(attempt)

        if review_pack and not errors:
            assignment = json.dumps(
                {"assignment": system, "input": user, "draft": obj},
                ensure_ascii=False,
            )
            review = call_with_validation(
                client,
                prompts.PACK_REVIEW_SYSTEM,
                assignment,
                _validate_review,
                max_retries,
                temperature=0.0,
                review_pack=False,
                stage="pack_review",
                agent=agent,
                trial=trial,
                route=("grader", "pack"),
            )
            attempt["pack_review"] = review
            if not review["ok"]:
                errors.append("Could not obtain a valid asset pack review.")
                attempt["errors"] = errors
                attempt["validation_outcome"] = "review_failed"
                attempt["retry_status"] = "exhausted"
                break
            for category, findings in review["output"].items():
                errors.extend(f"{category}: {finding}" for finding in findings)
            attempt["errors"] = errors
            if not errors:
                attempt["validation_outcome"] = "validated"
                attempt["retry_status"] = "accepted"
            elif not has_more:
                attempt["validation_outcome"] = "validation_failed"
                attempt["retry_status"] = "exhausted"
            else:
                attempt["validation_outcome"] = "validation_failed"
                attempt["retry_status"] = "retry_scheduled"

        if not errors:
            attempt["validation_outcome"] = "validated"
            attempt["retry_status"] = "accepted"
            return {"ok": True, "output": obj, "warnings": warnings, "attempts": attempts}

        if not has_more:
            break
        prompt_user = (
            user
            + ("\n\nYOUR PREVIOUS DRAFT:\n" + raw_text if review_pack else "")
            + "\n\nYOUR PREVIOUS ANSWER WAS REJECTED FOR THESE REASONS:\n- "
            + "\n- ".join(errors)
            + "\nReturn a corrected answer as a single JSON object only."
        )

    return {"ok": False, "output": obj, "warnings": last_warnings, "attempts": attempts}


def _validate_review(review: dict) -> Tuple[List[str], List[str]]:
    if set(review) != {"evidence", "role", "required_output"}:
        return ["Review must cover evidence, role and required_output."], []
    for category, findings in review.items():
        if not isinstance(findings, list) or not all(isinstance(f, str) and f.strip() for f in findings):
            return [f"{category} must be an array of non-empty findings."], []
    return [], []


def run_advocate(client, key: str, max_retries: int = 2,
                 temperature: Optional[float] = None,
                 trial_id: Optional[str] = None) -> dict:
    p = ADVOCATES[key]
    res = call_with_validation(
        client,
        prompts.advocate_system(key, p),
        prompts.advocate_user(),
        validate_advocate,
        max_retries,
        temperature,
        review_pack=True,
        stage="advocate",
        agent=key,
        trial=trial_id,
        route=("advocate", key),
    )
    res.update({
        "key": key,
        "name": p["name"],
        "side": p["side"],
        "model": getattr(client, "model", "?"),
        "prompt_variant": "advocate",
    })
    return res


def run_judge(
    client, key: str, advocate_blocks: List[str], max_retries: int = 2,
    temperature: Optional[float] = None, variant: str = "full", review_pack: bool = False,
    trial_id: Optional[str] = None,
) -> dict:
    p = JUDGES[key]
    res = call_with_validation(
        client,
        prompts.judge_system(key, p, variant),
        prompts.judge_user(advocate_blocks),
        lambda o: validate_judge(o, key),
        max_retries,
        temperature,
        review_pack=review_pack,
        stage="judge",
        agent=key,
        trial=trial_id,
        route=("judge", key),
    )
    res.update({
        "key": key,
        "name": f"{p['name']} - {p['title']}",
        "based_on": p["based_on"],
        "model": getattr(client, "model", "?"),
        "variant": variant,
        "prompt_variant": variant,
    })
    return res


def make_blocks(advocate_results: Dict[str, dict], order: List[str]) -> List[str]:
    return [
        prompts.render_advocate_output(k, ADVOCATES[k], advocate_results[k]["output"]) for k in order
    ]


def run_advocates(client, workers: int = 4, max_retries: int = 2,
                  temperature: Optional[float] = None,
                  out_dir: Optional[Path] = None,
                  trial_id: Optional[str] = None) -> Dict[str, dict]:
    _validate_retry_count(max_retries)
    if out_dir is not None:
        trial_id = trial_id or Path(out_dir).name
    keys = list(ADVOCATES)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {k: ex.submit(run_advocate, client, k, max_retries, temperature, trial_id) for k in keys}
        results = {k: f.result() for k, f in futs.items()}
    if out_dir is not None:
        for key, result in results.items():
            _dump(Path(out_dir) / "advocates" / f"{key}.json", result)
    bad = [k for k, r in results.items() if not r["ok"]]
    if bad:
        raise PipelineError(
            "Advocate output failed validation after retries for: " + ", ".join(bad)
            + ". Inspect the saved attempts for details."
        )
    return results


def run_judges(client, advocate_results: Dict[str, dict], order: List[str], workers: int = 3,
               max_retries: int = 2, temperature: Optional[float] = None,
               variant: str = "full", review_pack: bool = False,
               trial_id: Optional[str] = None) -> Dict[str, dict]:
    """Each judge is a separate, stateless call. No judge ever sees another judge's ruling."""
    _validate_retry_count(max_retries)
    blocks = make_blocks(advocate_results, order)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            k: ex.submit(run_judge, client, k, blocks, max_retries, temperature,
                         variant, review_pack, trial_id)
            for k in JUDGES
        }
        return {k: f.result() for k, f in futs.items()}


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def _case_execution_mode(adv_client, judge_client) -> str:
    adv_mode = execution_mode(adv_client)
    judge_mode = execution_mode(judge_client)
    return adv_mode if adv_mode == judge_mode else f"{adv_mode}+{judge_mode}"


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
    _validate_retry_count(max_retries)
    out_dir = Path(out_dir)
    trial_id = out_dir.name
    t0 = time.time()
    adv = run_advocates(
        adv_client,
        max_retries=max_retries,
        temperature=adv_temperature,
        out_dir=out_dir,
        trial_id=trial_id,
    )

    order = list(ADVOCATES)
    if shuffle:
        random.Random(seed).shuffle(order)

    judges = run_judges(
        judge_client,
        adv,
        order,
        max_retries=max_retries,
        temperature=judge_temperature,
        review_pack=True,
        trial_id=trial_id,
    )

    advocate_prompts = {
        k: prompt_digest(prompts.advocate_system(k, p)) for k, p in ADVOCATES.items()
    }
    results = {
        "schema_version": SCHEMA_VERSION,
        "run_id": trial_id,
        "case_id": "TRB-JS-001",
        "seed": seed,
        "reviewed": True,
        "execution_mode": _case_execution_mode(adv_client, judge_client),
        "prompt_version": prompts.PROMPT_VERSION,
        "prompt_hashes": {
            "advocates": advocate_prompts,
            "judges": judge_prompt_hashes(),
        },
        "generator_models": {
            "advocates": getattr(adv_client, "model", "?"),
            "judges": getattr(judge_client, "model", "?"),
        },
        "provider_config": {
            "advocates": client_snapshot(adv_client),
            "judges": client_snapshot(judge_client),
        },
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
