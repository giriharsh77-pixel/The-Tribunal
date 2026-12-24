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
import json
from pathlib import Path

from .evals import fact_discipline, persona_fidelity
from .experiments import ablation, order_effect, stability
from .llm import LLMError, _load_dotenv, make_client, resolve_provider_name
from .pipeline import PipelineError, run_case
from .routing import (
    EXECUTION_VERSIONS,
    PARTICIPANTS,
    RoutingError,
    build_assignment,
    build_routed_client,
)
from .safeguards import assert_live_execution_allowed
from .report import render_case_report, render_experiment_report
from . import public_free, prompts
from .llm import extract_json, _routed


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


def _participant_models(args) -> dict:
    return {
        participant: getattr(args, f"model_{participant}", None)
        for participant in PARTICIPANTS
    }


def _routed_run_client(args):
    """Build the dual-version routed client for ``run`` (raises LLMError).

    Model assignment is validated before any run directory is created, so a
    rejected assignment leaves no partial output behind.
    """
    version = args.execution_version
    flags = _participant_models(args)
    supplied = {k: v for k, v in flags.items() if v not in (None, "")}
    if version == "single_llm":
        conflicting = sorted(v for v in set(supplied.values()) if v != args.model)
        if args.model is not None and conflicting:
            raise RoutingError(
                "single_llm received more than one model identifier: "
                + ", ".join(sorted({args.model, *conflicting})) + "."
            )
        if len(supplied) > 1:
            assignment = build_assignment("single_llm", models=supplied)
        else:
            single = args.model or (next(iter(supplied.values())) if supplied else None)
            assignment = build_assignment("single_llm", model=single)
    else:
        assignment = build_assignment("multi_llm", model=args.model, models=supplied)

    resolved = resolve_provider_name(args.provider)
    if resolved != "mock":
        assert_live_execution_allowed(os.environ.get("TRIBUNAL_OPERATOR_ID"))
    return build_routed_client(
        assignment,
        reviewer_model=args.reviewer_model,
        default_provider=args.provider,
        base_url=args.base_url,
        api_key=args.api_key,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        reasoning_effort=args.reasoning_effort,
    ), assignment


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tribunal", description="Tribunal: Jon Snow case pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run all 4 advocates, then all 3 judges")
    _add_model_args(r)
    r.add_argument(
        "--execution-version", choices=list(EXECUTION_VERSIONS), default=None,
        help=("dual-version execution: single_llm = one model for all seven "
              "participants; multi_llm = one distinct model per participant "
              "(requires --model-<participant> for all seven). Omitted keeps the "
              "legacy single-provider run."),
    )
    for _participant in PARTICIPANTS:
        r.add_argument(
            f"--model-{_participant}", default=None,
            help=f"model for participant {_participant!r} (multi_llm / single_llm)",
        )
    r.add_argument(
        "--reviewer-model", default=None,
        help=("model for the auxiliary pack reviewer, configured separately from "
              "the seven participant models (required for multi_llm)"),
    )
    r.add_argument("--shuffle", action="store_true", help="shuffle advocate order shown to judges")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--repeat", type=int, default=1, help="number of independent full runs")
    r.add_argument("--out", default="runs", help="parent folder for run output")

    d = sub.add_parser("diagnose", help="one operator-authorized public-free provider diagnostic")
    d.add_argument("--mode", choices=("connectivity", "advocate"), default="connectivity")
    d.add_argument("--model", default=None, help="fixed administrator-approved vendor/model:free")
    d.add_argument("--confirm-live", action="store_true", help="explicitly authorize one live request")
    d.add_argument("--max-tokens", type=int, default=None)
    d.add_argument("--json-mode", action="store_true")
    d.add_argument("--reasoning", choices=("on", "off"), default=None)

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
    if getattr(args, "provider", "mock") != "mock" and os.environ.get("TRIBUNAL_PROVIDER") != "mock":
        _load_dotenv()

    try:
        if args.cmd == "diagnose":
            if not args.confirm_live:
                print("error: diagnostic requires --confirm-live", file=sys.stderr)
                return 2
            if args.model is not None:
                os.environ["TRIBUNAL_PUBLIC_SINGLE_MODEL"] = args.model
            if args.max_tokens is not None:
                os.environ["TRIBUNAL_PUBLIC_MAX_TOKENS"] = str(args.max_tokens)
            if args.json_mode:
                os.environ["TRIBUNAL_PUBLIC_JSON_MODE"] = "true"
            if args.reasoning is not None:
                os.environ["TRIBUNAL_PUBLIC_REASONING_ENABLED"] = (
                    "true" if args.reasoning == "on" else "false"
                )
            settings = public_free.Settings.load({}, version="single_llm")
            with public_free.public_trial({}, confirmed=True, version="single_llm") as client:
                started = time.monotonic()
                system = "Return JSON only with a short connectivity acknowledgement."
                user = '{"diagnostic":"connectivity"}'
                route = ("advocate", "jon")
                if args.mode == "advocate":
                    system = prompts.advocate_system("jon", __import__("tribunal.profiles", fromlist=["ADVOCATES"]).ADVOCATES["jon"])
                    user = prompts.advocate_user()
                try:
                    with _routed(route):
                        raw = client.complete(system, user)
                    parsed = extract_json(raw)
                    schema_errors = []
                    if args.mode == "advocate":
                        from .validate import validate_advocate
                        schema_errors, _ = validate_advocate(parsed, key="jon", strict=True)
                    schema_failed = bool(schema_errors) if args.mode == "advocate" else False
                    expected_fields = [
                        "position", "argument", "strongest_against", "doubt",
                        "closing", "tone", "admissions", "open_questions",
                    ]
                    returned_fields = sorted(str(k)[:80] for k in parsed) if isinstance(parsed, dict) else []
                    schema_metadata = {
                        "returned_fields": returned_fields,
                        "expected_fields": expected_fields,
                        "missing_fields": sorted(set(expected_fields) - set(returned_fields)),
                        "unexpected_fields": sorted(set(returned_fields) - set(expected_fields)),
                        "output_character_count": len(raw),
                    }
                    payload = {"status": "failed" if schema_failed else "ok", "requested_model": settings.model,
                               "content_exists": bool(raw), "json_valid": True,
                               "schema_valid": not schema_errors if args.mode == "advocate" else None,
                               "schema_errors": schema_errors if args.mode == "advocate" else [],
                               "response_duration_ms": round((time.monotonic() - started) * 1000, 3),
                               "failure_category": "validation_rejection" if schema_failed else None,
                               "diagnostics": schema_metadata}
                except LLMError as exc:
                    payload = {"status": "failed", "requested_model": settings.model,
                               "content_exists": False, "response_duration_ms": round((time.monotonic() - started) * 1000, 3),
                               "failure_category": getattr(exc, "category", "provider_error"),
                               "json_valid": False, "schema_valid": False if args.mode == "advocate" else None,
                               "diagnostics": getattr(exc, "diagnostics", {})}
                except (ValueError, TypeError, KeyError) as exc:
                    payload = {"status": "failed", "requested_model": settings.model,
                               "content_exists": True, "response_duration_ms": round((time.monotonic() - started) * 1000, 3),
                               "failure_category": "invalid_response_json", "json_valid": False,
                               "schema_valid": False if args.mode == "advocate" else None,
                               "diagnostics": {}}
            print(json.dumps(payload, sort_keys=True))
            return 0 if payload["status"] == "ok" else 1
        if args.cmd == "run":
            assignment = None
            if args.execution_version:
                client, assignment = _routed_run_client(args)
                adv = judge = client
            else:
                adv = _client(args, args.advocate_model)
                judge = _client(args, args.judge_model)
            adv_label, judge_label = adv.model, judge.model
            if assignment is not None:
                shared = (
                    assignment.models[PARTICIPANTS[0]]
                    if assignment.version == "single_llm" else "multi-llm"
                )
                adv_label = judge_label = shared
            stamp = time.strftime("%Y%m%d-%H%M%S")
            for i in range(args.repeat):
                suffix = f"-r{i + 1:02d}" if args.repeat > 1 else ""
                out_dir = Path(args.out) / f"{stamp}-{_slug(adv_label)}__{_slug(judge_label)}{suffix}"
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
