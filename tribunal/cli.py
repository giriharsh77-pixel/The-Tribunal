"""Command line interface.

  python -m tribunal run       [--repeat N] [--shuffle]       run the full case
  python -m tribunal stability --run DIR -n 10                judge consistency + disagreement
  python -m tribunal order     --run DIR -n 10                advocate-order effect
  python -m tribunal ablation  --run DIR -n 5                 full vs no-questions vs bare judge
  python -m tribunal persona   --runs DIR [DIR ...]           persona fidelity (LLM-graded)
  python -m tribunal facts     --runs DIR [DIR ...]           fact discipline (LLM-graded)
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

from .evals import fact_discipline, persona_fidelity
from .experiments import ablation, order_effect, stability
from .llm import LLMError, _load_dotenv, make_client, resolve_provider_name
from .pipeline import PipelineError, run_case
from .safeguards import assert_live_execution_allowed
from .report import render_case_report, render_experiment_report


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-") or "model"


def _add_model_args(p: argparse.ArgumentParser, roles=("advocate", "judge")) -> None:
    p.add_argument(
        "--provider", choices=["gemini", "openrouter", "openai", "mock"], default=None,
        help=("live provider: gemini (default), openrouter, or openai (generic "
              "OpenAI-compatible via TRIBUNAL_BASE_URL); mock = offline synthetic demo. "
              "Omitted uses TRIBUNAL_PROVIDER or the Gemini default."),
    )
    p.add_argument("--base-url", default=None,
                   help="generic provider endpoint override (else env TRIBUNAL_BASE_URL)")
    p.add_argument("--api-key", default=None,
                   help="generic provider key override (else provider env/Secrets key)")
    p.add_argument("--model", default=None,
                   help="model override (else GEMINI_MODEL / OPENROUTER_MODEL / TRIBUNAL_MODEL)")
    for r in roles:
        p.add_argument(f"--{r}-model", default=None, help=f"override the model used for the {r} role")
    p.add_argument("--temperature", type=float, default=None,
                   help="sampling temperature (stability tests need > 0; graders default to 0)")
    p.add_argument("--max-tokens", type=int, default=None,
                   help="maximum output token budget (else TRIBUNAL_MAX_TOKENS, default 1800)")
    p.add_argument("--reasoning-effort", default=None,
                   help="optional provider-supported reasoning level, e.g. low for Gemini")
    p.add_argument("--max-retries", type=int, default=2)


def _client(args, model_override=None, default_temp=None):
    temp = args.temperature if args.temperature is not None else default_temp
    resolved = resolve_provider_name(args.provider)
    if resolved != "mock":
        # Live CLI execution requires the same server-side policy as the web UI:
        # explicitly enabled, an allow-list and an authorized operator id. Never
        # fall back to a paid/live provider implicitly.
        assert_live_execution_allowed(os.environ.get("TRIBUNAL_OPERATOR_ID"))
    return make_client(args.provider, base_url=args.base_url, api_key=args.api_key,
                       model=model_override or args.model, temperature=temp,
                       max_tokens=args.max_tokens, reasoning_effort=args.reasoning_effort)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tribunal", description="Tribunal: Jon Snow case pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run all 4 advocates, then all 3 judges")
    _add_model_args(r)
    r.add_argument("--shuffle", action="store_true", help="shuffle advocate order shown to judges")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--repeat", type=int, default=1, help="number of independent full runs")
    r.add_argument("--out", default="runs", help="parent folder for run output")

    for name, hlp in (("stability", "repeat the judges on a saved run"),
                      ("order", "shuffle advocate order on a saved run"),
                      ("ablation", "compare judge prompt variants on a saved run")):
        sp = sub.add_parser(name, help=hlp)
        _add_model_args(sp, roles=("judge",))
        sp.add_argument("--run", required=True, help="run folder containing results.json")
        sp.add_argument("-n", type=int, default=5, help="repeats")
        if name == "order":
            sp.add_argument("--seed", type=int, default=0)

    for name, hlp in (("persona", "persona fidelity: Must admit / Must not checks"),
                      ("facts", "fact discipline: invented / out-of-bounds claims")):
        sp = sub.add_parser(name, help=hlp)
        _add_model_args(sp, roles=("grader",))
        sp.add_argument("--runs", nargs="+", required=True, help="one or more run folders")
        sp.add_argument("--out", default="runs/evals")
        sp.add_argument("--no-judges", action="store_true", help="grade advocates only")
        sp.add_argument("--workers", type=int, default=4)

    args = ap.parse_args(argv)

    # Preserve legacy local `.env` loading for live CLI usage only. Offline mock
    # commands and tests never read `.env`; Streamlit uses server Secrets instead.
    if args.provider != "mock" and os.environ.get("TRIBUNAL_PROVIDER") != "mock":
        _load_dotenv()

    try:
        if args.cmd == "run":
            adv = _client(args, args.advocate_model)
            judge = _client(args, args.judge_model)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            for i in range(args.repeat):
                suffix = f"-r{i + 1:02d}" if args.repeat > 1 else ""
                out_dir = Path(args.out) / f"{stamp}-{_slug(adv.model)}__{_slug(judge.model)}{suffix}"
                try:
                    out_dir.mkdir(parents=True, exist_ok=False)
                except FileExistsError:
                    raise PipelineError(f"Run directory already exists: {out_dir}. Choose a new --out directory.")
                res = run_case(adv, judge, out_dir, seed=args.seed + i, shuffle=args.shuffle,
                               max_retries=args.max_retries,
                               adv_temperature=args.temperature, judge_temperature=args.temperature)
                (out_dir / "report.md").write_text(render_case_report(res), encoding="utf-8")
                print(f"Saved to {out_dir}")
                for k, j in res["judges"].items():
                    v = j["output"]["verdict"] if j.get("ok") else "INVALID"
                    print(f"  {j['name']}: {v}")
            return 0

        if args.cmd in ("stability", "order", "ablation"):
            judge = _client(args, args.judge_model)
            run_dir = Path(args.run)
            if args.cmd == "stability":
                exp = stability(judge, run_dir, n=args.n, temperature=args.temperature,
                                max_retries=args.max_retries)
            elif args.cmd == "order":
                exp = order_effect(judge, run_dir, n=args.n, seed=args.seed,
                                   temperature=args.temperature, max_retries=args.max_retries)
            else:
                exp = ablation(judge, run_dir, n=args.n, temperature=args.temperature,
                               max_retries=args.max_retries)
            md = render_experiment_report(exp)
            (run_dir / "experiments" / f"{exp['experiment']}.md").write_text(md, encoding="utf-8")
            print(md)
            return 0

        grader = _client(args, args.grader_model, default_temp=0.0)
        fn = persona_fidelity if args.cmd == "persona" else fact_discipline
        out = fn(grader, args.runs, Path(args.out), include_judges=not args.no_judges,
                 workers=args.workers, max_retries=args.max_retries,
                 temperature=args.temperature if args.temperature is not None else 0.0)
        fname = "persona_fidelity.md" if args.cmd == "persona" else "fact_discipline.md"
        print((Path(args.out) / fname).read_text(encoding="utf-8"))
        return 0
    except (LLMError, PipelineError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
