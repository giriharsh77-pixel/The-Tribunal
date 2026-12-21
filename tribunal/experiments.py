"""Judge experiments on a saved run: stability, advocate-order effect, ablation.

All three reuse the SAME four advocate arguments from a previous run, so the only thing that
varies is the judge call. Results are reported per judge and as agreement statistics; there is
no combined verdict anywhere.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

from .pipeline import run_judges, _dump
from .profiles import ADVOCATES, JUDGES

ABLATION_VARIANTS = ["full", "no_questions", "bare"]


def load_run(run_dir: Path) -> dict:
    return json.loads((Path(run_dir) / "results.json").read_text(encoding="utf-8"))


def _verdict(res: dict) -> str:
    if res.get("ok") and res.get("output"):
        return res["output"]["verdict"]
    return "INVALID"


def _agreement(per_judge: Dict[str, List[str]], n: int) -> dict:
    """Do the three judges split? Computed over n repeated trials of the same input."""
    keys = list(JUDGES)
    joint = Counter(", ".join(f"{k}={per_judge[k][i]}" for k in keys) for i in range(n))
    all_agree = sum(1 for i in range(n) if len({per_judge[k][i] for k in keys}) == 1)
    pairs = {}
    for a_i, a in enumerate(keys):
        for b in keys[a_i + 1:]:
            same = sum(1 for i in range(n) if per_judge[a][i] == per_judge[b][i])
            pairs[f"{a}-{b}"] = round(same / n, 3)
    return {"joint_patterns": dict(joint), "all_agree_rate": round(all_agree / n, 3),
            "pairwise_agreement": pairs}


def stability(judge_client, run_dir: Path, n: int = 5, temperature: Optional[float] = None,
              max_retries: int = 2) -> dict:
    """Same input repeated n times. Is each judge consistent, and do the judges split?"""
    base = load_run(run_dir)
    order = base["advocate_order_shown_to_judges"]
    per_judge: Dict[str, List[str]] = {k: [] for k in JUDGES}
    for _ in range(n):
        res = run_judges(judge_client, base["advocates"], order, max_retries=max_retries,
                         temperature=temperature)
        for k, r in res.items():
            per_judge[k].append(_verdict(r))
    summary = {k: {"verdicts": v, "counts": dict(Counter(v)), "stable": len(set(v)) == 1}
               for k, v in per_judge.items()}
    out = {"experiment": "stability", "runs": n, "judge_model": getattr(judge_client, "model", "?"),
           "temperature": temperature, "per_judge": summary, "agreement": _agreement(per_judge, n)}
    _dump(Path(run_dir) / "experiments" / "stability.json", out)
    return out


def order_effect(judge_client, run_dir: Path, n: int = 5, seed: int = 0,
                 temperature: Optional[float] = None, max_retries: int = 2) -> dict:
    """Same arguments, n different presentation orders. Do verdicts move with the order?"""
    base = load_run(run_dir)
    keys = list(ADVOCATES)
    rows = []
    per_judge: Dict[str, List[str]] = {k: [] for k in JUDGES}
    for i in range(n):
        order = keys[:]
        random.Random(seed + i).shuffle(order)
        res = run_judges(judge_client, base["advocates"], order, max_retries=max_retries,
                         temperature=temperature)
        rows.append({"order": order, **{k: _verdict(r) for k, r in res.items()}})
        for k, r in res.items():
            per_judge[k].append(_verdict(r))
    summary = {k: {"counts": dict(Counter(v)), "order_sensitive": len(set(v)) > 1}
               for k, v in per_judge.items()}
    out = {"experiment": "order_effect", "runs": n, "seed": seed,
           "judge_model": getattr(judge_client, "model", "?"), "temperature": temperature,
           "rows": rows, "per_judge": summary, "agreement": _agreement(per_judge, n)}
    _dump(Path(run_dir) / "experiments" / "order_effect.json", out)
    return out


def ablation(judge_client, run_dir: Path, n: int = 5, temperature: Optional[float] = None,
             max_retries: int = 2) -> dict:
    """Compare three judge prompts on identical input:
      full         persona + books + 'questions the judge must ask'
      no_questions persona + books, question block removed
      bare         no persona at all (generic judge); the three judges share one prompt, so this is
                   the base model's own leaning, sampled three times per repeat.
    """
    base = load_run(run_dir)
    order = base["advocate_order_shown_to_judges"]
    data: Dict[str, Dict[str, List[str]]] = {v: {k: [] for k in JUDGES} for v in ABLATION_VARIANTS}
    for v in ABLATION_VARIANTS:
        for _ in range(n):
            res = run_judges(judge_client, base["advocates"], order, max_retries=max_retries,
                             temperature=temperature, variant=v)
            for k, r in res.items():
                data[v][k].append(_verdict(r))

    majority_full = {k: Counter(data["full"][k]).most_common(1)[0][0] for k in JUDGES}
    variants_out = {}
    shift = {}
    for v in ABLATION_VARIANTS:
        per_judge = {}
        for k in JUDGES:
            vals = data[v][k]
            per_judge[k] = {
                "verdicts": vals,
                "counts": dict(Counter(vals)),
                "justified_rate": round(sum(1 for x in vals if x == "JUSTIFIED") / n, 3),
            }
        variants_out[v] = {"per_judge": per_judge, "agreement": _agreement(data[v], n)}
        shift[v] = {k: round(sum(1 for x in data[v][k] if x != majority_full[k]) / n, 3) for k in JUDGES}

    pooled_bare = Counter(x for k in JUDGES for x in data["bare"][k])
    out = {"experiment": "ablation", "runs": n, "judge_model": getattr(judge_client, "model", "?"),
           "temperature": temperature, "majority_verdict_full": majority_full,
           "variants": variants_out, "shift_from_full_majority": shift,
           "bare_pooled_counts": dict(pooled_bare)}
    _dump(Path(run_dir) / "experiments" / "ablation.json", out)
    return out
