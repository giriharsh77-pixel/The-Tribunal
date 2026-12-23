"""Judge experiments on a saved run: stability, advocate-order effect, ablation.

All three reuse the SAME four advocate arguments from a previous run, so the only thing that
varies is the judge call. Results are reported per judge and as agreement statistics; there is
no combined verdict anywhere. Invalid observations are retained for audit but never count as
valid verdicts, stable outcomes, agreement or majority support.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

from . import prompts
from .pipeline import _dump, run_judges
from .profiles import ADVOCATES, JUDGES
from .provenance import (
    MIN_VALID_OBSERVATIONS,
    SCHEMA_VERSION,
    client_snapshot,
    execution_mode,
    generator_models_from_result,
    judge_prompt_hashes,
    source_run_provenance,
)

ABLATION_VARIANTS = ["full", "no_questions", "name_only", "bare"]
VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")


def load_run(run_dir: Path) -> dict:
    return json.loads((Path(run_dir) / "results.json").read_text(encoding="utf-8"))


def _validate_n(n: int) -> None:
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("n must be a positive integer repetition count.")


def _verdict(res: dict) -> str:
    if (isinstance(res, dict) and res.get("ok") is True
            and isinstance(res.get("output"), dict)
            and res["output"].get("verdict") in VERDICTS):
        return res["output"]["verdict"]
    return "INVALID"


def _observation(record: dict, trial_index: int, **extra) -> dict:
    obs = dict(record) if isinstance(record, dict) else {"ok": False, "output": None,
                                                         "attempts": []}
    obs["trial_index"] = trial_index
    obs.update(extra)
    return obs


def _rate(numerator: int, denominator: int, min_n: int = MIN_VALID_OBSERVATIONS):
    if denominator < min_n:
        return None
    return round(numerator / denominator, 3)


def _summarize(observations: List[dict], mode: str) -> dict:
    verdicts = [_verdict(o) for o in observations]
    valid = [v for v in verdicts if v in VERDICTS]
    counts = Counter(valid)
    n_total = len(verdicts)
    n_valid = len(valid)
    n_invalid = n_total - n_valid
    flag_key = "stable" if mode == "stability" else "order_sensitive"
    available_key = "stability_available" if mode == "stability" else "order_sensitivity_available"
    if n_valid < MIN_VALID_OBSERVATIONS:
        flag = None
    elif mode == "stability":
        flag = len(counts) == 1
    else:
        flag = len(counts) > 1
    summary = {
        "verdicts": verdicts,
        "counts": dict(counts),
        "total_trials": n_total,
        "valid_trials": n_valid,
        "invalid_trials": n_invalid,
        "excluded_trials": n_invalid,
        "effective_n": n_valid,
        "justified_rate": _rate(counts.get("JUSTIFIED", 0), n_valid),
        flag_key: flag,
        available_key: n_valid >= MIN_VALID_OBSERVATIONS,
        "observations": observations,
    }
    return summary


def _agreement(per_judge_obs: Dict[str, List[dict]]) -> dict:
    """Agreement statistics computed only over trials where the relevant judges are valid."""
    keys = list(JUDGES)
    verdicts = {k: [_verdict(o) for o in per_judge_obs[k]] for k in keys}
    n = max((len(v) for v in verdicts.values()), default=0)

    all_numerator = 0
    all_effective = 0
    joint = Counter()
    for i in range(n):
        row = {k: verdicts[k][i] for k in keys}
        if all(v in VERDICTS for v in row.values()):
            all_effective += 1
            if len(set(row.values())) == 1:
                all_numerator += 1
            joint[", ".join(f"{k}={row[k]}" for k in keys)] += 1

    pairwise: Dict[str, dict] = {}
    for a_i, a in enumerate(keys):
        for b in keys[a_i + 1:]:
            numerator = 0
            effective = 0
            for i in range(n):
                va, vb = verdicts[a][i], verdicts[b][i]
                if va in VERDICTS and vb in VERDICTS:
                    effective += 1
                    if va == vb:
                        numerator += 1
            excluded = n - effective
            pairwise[f"{a}-{b}"] = {
                "numerator": numerator,
                "effective_n": effective,
                "excluded_trials": excluded,
                "rate": _rate(numerator, effective),
                "available": effective >= MIN_VALID_OBSERVATIONS,
            }

    all_detail = {
        "numerator": all_numerator,
        "effective_n": all_effective,
        "excluded_trials": n - all_effective,
        "rate": _rate(all_numerator, all_effective),
        "available": all_effective >= MIN_VALID_OBSERVATIONS,
    }
    return {
        "all_agree": all_detail,
        "all_agree_rate": all_detail["rate"],
        "pairwise": pairwise,
        "pairwise_agreement": {k: v["rate"] for k, v in pairwise.items()},
        "joint_patterns": dict(joint),
    }


def _sample_sizes(agreement: dict, n: int) -> dict:
    all_detail = agreement["all_agree"]
    return {
        "total_trials": n,
        "min_valid_observations": MIN_VALID_OBSERVATIONS,
        "all_judges_valid": all_detail["effective_n"],
        "excluded_from_all_agreement": all_detail["excluded_trials"],
    }


def _base_out(experiment: str, judge_client, run_dir: Path, base: dict, n: int,
              temperature: Optional[float]) -> dict:
    mode = execution_mode(judge_client)
    synthetic = mode == "mock" or bool(getattr(judge_client, "simulated_review", False))
    return {
        "schema_version": SCHEMA_VERSION,
        "experiment": experiment,
        "runs": n,
        "reviewed": False,
        "execution_mode": mode,
        "synthetic": synthetic,
        "empirical_measurement": not synthetic,
        "evidence_class": "synthetic_deterministic_demo" if synthetic else "model_generated_observation",
        "human_verified": False,
        "human_verification": "not_performed",
        "source_run_id": Path(run_dir).name,
        "source_run": source_run_provenance(run_dir, base),
        "judge_model": getattr(judge_client, "model", "?"),
        "generator_models": generator_models_from_result(base),
        "provider_config": client_snapshot(judge_client),
        "temperature": temperature,
        "prompt_version": prompts.PROMPT_VERSION,
        "prompt_hashes": judge_prompt_hashes(),
        "min_valid_observations": MIN_VALID_OBSERVATIONS,
    }


def stability(judge_client, run_dir: Path, n: int = 5, temperature: Optional[float] = None,
              max_retries: int = 2) -> dict:
    """Same input repeated n times. Invalid outputs are excluded from valid metrics."""
    _validate_n(n)
    base = load_run(run_dir)
    order = base["advocate_order_shown_to_judges"]
    observations: Dict[str, List[dict]] = {k: [] for k in JUDGES}
    for trial_index in range(1, n + 1):
        res = run_judges(
            judge_client, base["advocates"], order, max_retries=max_retries,
            temperature=temperature, variant="full",
            trial_id=f"{Path(run_dir).name}:stability:{trial_index}",
        )
        for k, r in res.items():
            observations[k].append(_observation(r, trial_index))
    summary = {k: _summarize(observations[k], "stability") for k in JUDGES}
    agreement = _agreement(observations)
    out = _base_out("stability", judge_client, run_dir, base, n, temperature)
    out.update({
        "prompt_variant": "full",
        "per_judge": summary,
        "agreement": agreement,
        "sample_sizes": _sample_sizes(agreement, n),
    })
    _dump(Path(run_dir) / "experiments" / "stability.json", out)
    return out


def order_effect(judge_client, run_dir: Path, n: int = 5, seed: int = 0,
                 temperature: Optional[float] = None, max_retries: int = 2) -> dict:
    """Same arguments, n different presentation orders. Invalid outputs stay raw only."""
    _validate_n(n)
    base = load_run(run_dir)
    keys = list(ADVOCATES)
    rows = []
    observations: Dict[str, List[dict]] = {k: [] for k in JUDGES}
    for i in range(n):
        order = keys[:]
        random.Random(seed + i).shuffle(order)
        res = run_judges(
            judge_client, base["advocates"], order, max_retries=max_retries,
            temperature=temperature, variant="full",
            trial_id=f"{Path(run_dir).name}:order:{i + 1}",
        )
        row = {"trial": i + 1, "order": order,
               **{k: _verdict(r) for k, r in res.items()}}
        rows.append(row)
        for k, r in res.items():
            observations[k].append(_observation(r, i + 1, order=order))
    summary = {k: _summarize(observations[k], "order_effect") for k in JUDGES}
    agreement = _agreement(observations)
    out = _base_out("order_effect", judge_client, run_dir, base, n, temperature)
    out.update({
        "seed": seed,
        "prompt_variant": "full",
        "rows": rows,
        "per_judge": summary,
        "agreement": agreement,
        "sample_sizes": _sample_sizes(agreement, n),
    })
    _dump(Path(run_dir) / "experiments" / "order_effect.json", out)
    return out


def _majority(observations: List[dict]) -> dict:
    verdicts = [_verdict(o) for o in observations]
    valid = [v for v in verdicts if v in VERDICTS]
    counts = Counter(valid)
    invalid = len(verdicts) - len(valid)
    detail = {
        "counts": dict(counts),
        "total_trials": len(verdicts),
        "valid_trials": len(valid),
        "invalid_trials": invalid,
        "excluded_trials": invalid,
        "effective_n": len(valid),
        "majority": None,
        "tie": False,
        "status": "unavailable",
    }
    if len(valid) < MIN_VALID_OBSERVATIONS:
        return detail
    top = counts.most_common()
    highest = top[0][1]
    leaders = [verdict for verdict, count in top if count == highest]
    if len(leaders) != 1:
        detail.update({"tie": True, "status": "tie"})
        return detail
    detail.update({"majority": leaders[0], "status": "available"})
    return detail


def ablation(judge_client, run_dir: Path, n: int = 5, temperature: Optional[float] = None,
             max_retries: int = 2) -> dict:
    """Compare four judge prompts on identical input:
      full          persona + books + questions the judge must ask
      no_questions  persona + books, question block removed
      name_only     only judge name/title/based_on identity (no profile content)
      bare          anonymous generic judge; model-visible prompt identical for all slots
    """
    _validate_n(n)
    base = load_run(run_dir)
    order = base["advocate_order_shown_to_judges"]
    observations: Dict[str, Dict[str, List[dict]]] = {
        v: {k: [] for k in JUDGES} for v in ABLATION_VARIANTS
    }
    for variant in ABLATION_VARIANTS:
        for trial_index in range(1, n + 1):
            res = run_judges(
                judge_client, base["advocates"], order, max_retries=max_retries,
                temperature=temperature, variant=variant,
                trial_id=f"{Path(run_dir).name}:ablation:{variant}:{trial_index}",
            )
            for k, r in res.items():
                observations[variant][k].append(
                    _observation(r, trial_index, variant=variant)
                )

    variants_out = {}
    for variant in ABLATION_VARIANTS:
        per_judge = {
            k: _summarize(observations[variant][k], "variant") for k in JUDGES
        }
        variants_out[variant] = {
            "prompt_variant": variant,
            "per_judge": per_judge,
            "agreement": _agreement(observations[variant]),
        }

    majority_details = {k: _majority(observations["full"][k]) for k in JUDGES}
    majority_verdict = {k: majority_details[k]["majority"] for k in JUDGES}
    majority_status = {k: majority_details[k]["status"] for k in JUDGES}

    shift = {}
    shift_details = {}
    for variant in ABLATION_VARIANTS:
        shift[variant] = {}
        shift_details[variant] = {}
        for k in JUDGES:
            valid = [v for v in (_verdict(o) for o in observations[variant][k])
                     if v in VERDICTS]
            majority = majority_verdict[k]
            if majority is None or len(valid) < MIN_VALID_OBSERVATIONS:
                rate = None
                numerator = None
            else:
                numerator = sum(1 for v in valid if v != majority)
                rate = round(numerator / len(valid), 3)
            shift[variant][k] = rate
            shift_details[variant][k] = {
                "numerator": numerator,
                "effective_n": len(valid),
                "excluded_trials": n - len(valid),
                "rate": rate,
            }

    bare_observations = [o for k in JUDGES for o in observations["bare"][k]]
    bare_counts = Counter(_verdict(o) for o in bare_observations
                          if _verdict(o) in VERDICTS)
    bare_invalid = sum(1 for o in bare_observations if _verdict(o) == "INVALID")
    bare_valid = sum(bare_counts.values())

    out = _base_out("ablation", judge_client, run_dir, base, n, temperature)
    out.update({
        "prompt_variant": "ablation:" + ",".join(ABLATION_VARIANTS),
        "variants": variants_out,
        "majority_verdict_full": majority_verdict,
        "majority_status_full": majority_status,
        "majority_full_details": majority_details,
        "shift_from_full_majority": shift,
        "shift_from_full_majority_details": shift_details,
        "bare_pooled_counts": dict(bare_counts),
        "bare_pooled_invalid": bare_invalid,
        "bare_pooled_total": len(bare_observations),
        "bare_pooled_valid": bare_valid,
        "bare_pooled_justified_rate": _rate(bare_counts.get("JUSTIFIED", 0), bare_valid),
    })
    _dump(Path(run_dir) / "experiments" / "ablation.json", out)
    return out
