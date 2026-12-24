"""Read-only research dashboard backed by actual saved schemas.

No figure invents metrics. Missing, legacy or incompatible artifacts render an explicit
unavailable annotation; compatible artifacts are plotted from their recorded fields and
carry provenance labels (live/mock, reviewed/unreviewed, legacy).
"""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Optional

import plotly.graph_objects as go
import streamlit as st

from .. import research_sources
from ..comparison import JUDGES as JUDGE_KEYS, build_comparison, comparison_csv, comparison_report
from ..evals import fact_discipline, persona_fidelity
from ..experiments import ablation, order_effect, stability
from ..llm import MockClient, sanitize_error_text
from ..pipeline import run_case
from ..profiles import ADVOCATES, JUDGES
from ..facts import FACTS
from . import components
from .components import empty_state, esc

_BG = "#101720"
_CARD = "#151D27"
_GOLD = "#C9A76A"
_TEXT = "#F3F0E8"
_MUTED = "#A6B1C1"
_DEFENSE = "#739BD0"
_PROSECUTION = "#D27B77"
_SUCCESS = "#4DBA91"
_WARNING = "#D6A956"

JUDGE_NAMES = {"kant": "Judge A (Kant)", "mill": "Judge B (Mill)", "arendt": "Judge C (Arendt)"}


def artifact_label(artifact: Any, *, context_mode: Optional[str] = None,
                   context_reviewed: Optional[bool] = None) -> str:
    """Describe provenance from recorded metadata only; never infer status.

    Explicit ``context_*`` values are allowed only when a caller has read the
    provenance from a sibling manifest or the current session's result record.
    """
    if not isinstance(artifact, dict) or artifact.get("schema_version") != 2:
        return "Legacy / unreviewed — no schema-v2 provenance"
    mode = artifact.get("execution_mode")
    if not mode:
        provenance = artifact.get("evaluator_provenance")
        if isinstance(provenance, dict):
            mode = provenance.get("execution_mode")
    if not mode and isinstance(context_mode, str) and context_mode:
        mode = context_mode
    reviewed_value = artifact.get("reviewed")
    if reviewed_value is None:
        reviewed_value = context_reviewed
    if reviewed_value is True:
        reviewed = "reviewed"
    elif reviewed_value is False:
        reviewed = "unreviewed"
    else:
        reviewed = "review status not recorded"
    mode_text = str(mode).capitalize() if mode else "Execution mode not recorded"
    return f"{mode_text} · {reviewed}"


def _empty(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message, x=0.5, y=0.5, xref="paper", yref="paper",
        showarrow=False, font=dict(color=_MUTED, size=13), align="center",
    )
    fig.update_layout(
        paper_bgcolor=_BG, plot_bgcolor=_BG,
        font=dict(color=_TEXT, family="sans-serif"),
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        height=320, margin=dict(l=30, r=30, t=55, b=30),
    )
    return fig


def _style(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(color=_TEXT, size=15)),
        paper_bgcolor=_BG, plot_bgcolor=_BG,
        font=dict(color=_TEXT, family="sans-serif"),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=_MUTED)),
        height=340, margin=dict(l=45, r=30, t=65, b=45),
        xaxis=dict(gridcolor="rgba(166,177,193,0.12)", tickfont=dict(color=_MUTED)),
        yaxis=dict(gridcolor="rgba(166,177,193,0.12)", tickfont=dict(color=_MUTED)),
    )
    return fig


def _compatible(data: Any, kind: str) -> Optional[dict]:
    if not isinstance(data, dict) or data.get("schema_version") != 2:
        return None
    return data


def _number(value) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def stability_figure(data: Any) -> go.Figure:
    label = artifact_label(data)
    payload = _compatible(data, "stability")
    if payload is None:
        return _empty(f"Unavailable — legacy/unreviewed artifact; no compatible schema-v2 data ({label}).")
    per_judge = payload.get("per_judge")
    if not isinstance(per_judge, dict) or not per_judge:
        return _empty("Unavailable — no compatible per-judge stability data recorded.")
    names, valid, invalid = [], [], []
    for key in ("kant", "mill", "arendt"):
        slot = per_judge.get(key)
        if not isinstance(slot, dict):
            continue
        v = _number(slot.get("valid_trials"))
        i = _number(slot.get("invalid_trials"))
        if v is None and i is None:
            continue
        names.append(JUDGE_NAMES[key])
        valid.append(v or 0.0)
        invalid.append(i or 0.0)
    if not names:
        return _empty("Unavailable — stability records lack valid/invalid observation counts.")
    fig = go.Figure()
    fig.add_bar(x=names, y=valid, name="Valid observations", marker_color=_SUCCESS)
    fig.add_bar(x=names, y=invalid, name="Invalid / excluded", marker_color=_PROSECUTION)
    fig.update_layout(barmode="group")
    return _style(fig, f"Stability observations · {label}")


def order_figure(data: Any) -> go.Figure:
    label = artifact_label(data)
    payload = _compatible(data, "order")
    if payload is None:
        return _empty(f"Unavailable — legacy/unreviewed artifact; no compatible schema-v2 data ({label}).")
    per_judge = payload.get("per_judge")
    if not isinstance(per_judge, dict) or not per_judge:
        return _empty("Unavailable — no compatible order-effect data recorded.")
    names, justified, not_justified, invalid = [], [], [], []
    for key in ("kant", "mill", "arendt"):
        slot = per_judge.get(key)
        if not isinstance(slot, dict):
            continue
        counts = slot.get("counts") if isinstance(slot.get("counts"), dict) else {}
        j = _number(counts.get("JUSTIFIED")) or 0.0
        n = _number(counts.get("NOT JUSTIFIED")) or 0.0
        inv = _number(slot.get("invalid_trials")) or 0.0
        names.append(JUDGE_NAMES[key])
        justified.append(j)
        not_justified.append(n)
        invalid.append(inv)
    if not names:
        return _empty("Unavailable — order-effect records are empty.")
    fig = go.Figure()
    fig.add_bar(x=names, y=justified, name="JUSTIFIED", marker_color=_GOLD)
    fig.add_bar(x=names, y=not_justified, name="NOT JUSTIFIED", marker_color=_DEFENSE)
    fig.add_bar(x=names, y=invalid, name="Invalid / excluded", marker_color=_PROSECUTION)
    fig.update_layout(barmode="stack")
    return _style(fig, f"Order-effect verdict counts · {label}")


def ablation_figure(data: Any) -> go.Figure:
    label = artifact_label(data)
    payload = _compatible(data, "ablation")
    if payload is None:
        return _empty(f"Unavailable — legacy/unreviewed artifact; no compatible schema-v2 data ({label}).")
    variants = payload.get("variants")
    if not isinstance(variants, dict) or not variants:
        return _empty("Unavailable — no compatible ablation variant data recorded.")
    names, justified, not_justified, invalid = [], [], [], []
    for variant in ("full", "no_questions", "name_only", "bare"):
        block = variants.get(variant)
        if not isinstance(block, dict):
            continue
        per_judge = block.get("per_judge")
        if not isinstance(per_judge, dict):
            continue
        j = n = inv = 0.0
        seen = False
        for key in ("kant", "mill", "arendt"):
            slot = per_judge.get(key)
            if not isinstance(slot, dict):
                continue
            counts = slot.get("counts") if isinstance(slot.get("counts"), dict) else {}
            j += _number(counts.get("JUSTIFIED")) or 0.0
            n += _number(counts.get("NOT JUSTIFIED")) or 0.0
            inv += _number(slot.get("invalid_trials")) or 0.0
            seen = True
        if seen:
            names.append(variant)
            justified.append(j)
            not_justified.append(n)
            invalid.append(inv)
    if not names:
        return _empty("Unavailable — ablation variants contain no usable per-judge counts.")
    fig = go.Figure()
    fig.add_bar(x=names, y=justified, name="JUSTIFIED", marker_color=_GOLD)
    fig.add_bar(x=names, y=not_justified, name="NOT JUSTIFIED", marker_color=_DEFENSE)
    fig.add_bar(x=names, y=invalid, name="Invalid / excluded", marker_color=_PROSECUTION)
    fig.update_layout(barmode="stack")
    return _style(fig, f"Ablation verdict counts · {label}")


def _agent_name(key: str) -> str:
    if key in JUDGES:
        return f"{JUDGES[key]['name']} ({JUDGES[key]['based_on']})"
    if key in ADVOCATES:
        return ADVOCATES[key]["name"]
    return key


def persona_figure(data: Any) -> go.Figure:
    label = artifact_label(data)
    payload = _compatible(data, "persona")
    if payload is None:
        return _empty(f"Unavailable — legacy/unreviewed artifact; no compatible schema-v2 data ({label}).")
    agents = payload.get("agents")
    if not isinstance(agents, dict) or not agents:
        return _empty("Unavailable — no compatible persona-fidelity aggregates recorded.")
    names, rates = [], []
    for key in sorted(agents):
        slot = agents.get(key)
        if not isinstance(slot, dict):
            continue
        items = slot.get("items")
        if not isinstance(items, dict):
            continue
        passed = total = 0.0
        for rubric in items.values():
            if not isinstance(rubric, dict):
                continue
            p = _number(rubric.get("passed"))
            t = _number(rubric.get("total"))
            if p is None or t is None or t <= 0:
                continue
            passed += p
            total += t
        if total <= 0:
            continue
        names.append(_agent_name(key))
        rates.append(round(100.0 * passed / total, 1))
    if not names:
        return _empty("Unavailable — persona-fidelity records contain no usable rubric counts.")
    fig = go.Figure()
    fig.add_bar(x=names, y=rates, marker_color=_DEFENSE,
                text=[f"{r}%" for r in rates], textposition="auto")
    fig.update_yaxes(title="Rubric items passed (%)", range=[0, 105])
    return _style(fig, f"Persona fidelity — rubric pass share · {label}")


def fact_discipline_figure(data: Any) -> go.Figure:
    label = artifact_label(data)
    payload = _compatible(data, "fact")
    if payload is None:
        return _empty(f"Unavailable — legacy/unreviewed artifact; no compatible schema-v2 data ({label}).")
    agents = payload.get("agents")
    if not isinstance(agents, dict) or not agents:
        return _empty("Unavailable — no compatible fact-discipline aggregates recorded.")
    names, rates = [], []
    for key in sorted(agents):
        slot = agents.get(key)
        if not isinstance(slot, dict):
            continue
        rate = _number(slot.get("problem_rate"))
        if rate is None:
            continue
        names.append(_agent_name(key))
        rates.append(round(rate * 100.0, 1))
    if not names:
        return _empty("Unavailable — fact-discipline records contain no usable problem rates.")
    fig = go.Figure()
    fig.add_bar(x=names, y=rates, marker_color=_WARNING,
                text=[f"{r}%" for r in rates], textposition="auto")
    fig.update_yaxes(title="Problem-claim rate (%)", range=[0, 105])
    return _style(fig, f"Fact discipline — flagged problem claims · {label}")


def performance_figure(data: Any) -> go.Figure:
    label = artifact_label(data)
    payload = _compatible(data, "performance")
    if payload is None:
        return _empty(f"Unavailable — legacy/unreviewed artifact; no compatible schema-v2 data ({label}).")
    per_agent = payload.get("per_agent")
    if not isinstance(per_agent, dict) or not per_agent:
        return _empty("Unavailable — no per-agent recorded durations available.")
    names, durations = [], []
    for key in sorted(per_agent):
        slot = per_agent.get(key)
        if not isinstance(slot, dict):
            continue
        value = _number(slot.get("duration_ms"))
        if value is None:
            continue
        names.append(_agent_name(key))
        durations.append(round(value, 3))
    if not names:
        return _empty("Unavailable — performance records lack numeric agent durations.")
    fig = go.Figure()
    fig.add_bar(x=names, y=durations, marker_color=_GOLD)
    fig.update_yaxes(title="Recorded provider-call duration (ms)")
    return _style(fig, f"Performance — recorded agent call durations · {label}")


_KINDS = (
    ("stability", "stability.json", "Stability", stability_figure),
    ("order", "order_effect.json", "Order effect", order_figure),
    ("ablation", "ablation.json", "Prompt ablation", ablation_figure),
    ("persona", "persona_fidelity.json", "Persona fidelity", persona_figure),
    ("facts", "fact_discipline.json", "Fact discipline", fact_discipline_figure),
    ("performance", "metrics.json", "Performance", performance_figure),
)

_FILENAME_TO_KIND = {filename: (kind, title, fn) for kind, filename, title, fn in _KINDS}


def discover_artifacts(base_dir: Path) -> dict[str, list[dict]]:
    """Delegate to hardened allow-list discovery; never returns server paths."""
    return research_sources.discover_artifacts(base_dir)


def build_mock_demo() -> dict:
    """Explicit offline synthetic demonstration using MockClient only.

    Executed only when the operator clicks the labelled demo button; writes to a
    temporary directory so saved runs are never mutated.
    """
    with TemporaryDirectory() as directory:
        root = Path(directory)
        run_dir = root / "20261222-demo-mock__mock"
        run_case(MockClient(), MockClient(), run_dir, seed=0)
        stability(MockClient(), run_dir, n=2)
        order_effect(MockClient(), run_dir, n=2, seed=0)
        ablation(MockClient(), run_dir, n=2)
        evals_dir = root / "evals"
        persona_fidelity(MockClient(), [run_dir], evals_dir, workers=4, max_retries=2)
        fact_discipline(MockClient(), [run_dir], evals_dir, workers=4, max_retries=2)
        out = {}
        for kind, filename, _title, _fn in _KINDS:
            if kind == "performance":
                path = run_dir / filename
            elif kind in ("persona", "facts"):
                path = evals_dir / filename
            else:
                path = run_dir / "experiments" / filename
            artifact = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(artifact, dict):
                artifact["synthetic"] = True
                artifact["empirical_measurement"] = False
                artifact["human_verified"] = False
                artifact["human_verification"] = "not_performed"
                artifact["simulated_review"] = True
                artifact["semantic_approval"] = False
            out[kind] = artifact
        return out


def _artifact_model(data: dict) -> str:
    for key in ("judge_model", "grader_model", "model", "generator_model", "advocate_model"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return "not recorded"


def _artifact_sample(data: dict) -> str:
    sample = data.get("sample_sizes")
    if isinstance(sample, dict) and sample.get("total_trials") is not None:
        return f"{sample.get('total_trials')} trial(s)"
    runs = data.get("runs")
    if isinstance(runs, int) and not isinstance(runs, bool):
        return f"{runs} trial(s)"
    return "not recorded"


def _display_artifact(kind: str, title: str, fn, data: dict, source: str,
                      run_name: str, key_prefix: str, *, context_mode: Optional[str] = None,
                      context_reviewed: Optional[bool] = None) -> None:
    label = artifact_label(data, context_mode=context_mode, context_reviewed=context_reviewed)
    st.markdown(f"#### {esc(title)}")
    st.caption(
        f"Experiment: {esc(title)} · Source: {esc(source)} · Run: {esc(run_name)} · "
        f"Provenance: {esc(label)}"
    )
    st.caption(
        f"Model: {esc(_artifact_model(data))} · Sample size: {esc(_artifact_sample(data))}"
    )
    if data.get("schema_version") != 2:
        st.warning(
            "Legacy/unreviewed artifact: recorded values are preserved but no schema-v2 "
            "provenance is available. It is not silently reinterpreted."
        )
    if data.get("model_selection"):
        st.caption(f"Model selection: {esc(data['model_selection'])} · provider-reported models: "
                   + esc(", ".join(data.get("responding_models", [])) or "not reported"))
    if data.get("synthetic") is True:
        st.warning(
            "Synthetic non-empirical demonstration — deterministic offline output, not an "
            "empirical measurement or live model finding. Assignment/mock review is simulated "
            "and not semantic approval; human verification was not performed."
        )
    if data.get("reviewed") is False:
        st.caption(
            "Research observations from the specified judge/grader client; unreviewed and "
            "not official case rulings. Experimental calls are distinct from the reviewed case run."
        )
    same_model = data.get("same_model_as_generator")
    warnings = data.get("warnings") if isinstance(data.get("warnings"), list) else []
    if same_model is True:
        st.warning(
            "Same-model evaluation: the grader used the generator's model. Scores are not "
            "independent ground truth; obtain human review before drawing conclusions."
        )
    if warnings:
        st.caption("Recorded warnings: " + "; ".join(str(w) for w in warnings))
    fig = fn(data)
    st.plotly_chart(fig, width="stretch", key=f"{key_prefix}_{kind}", theme=None)
    with st.expander(f"Text / data equivalent — {title}", expanded=False):
        st.json(data)


def render_research() -> None:
    components.eyebrow("Research observations")
    st.header("Research Lab")
    st.caption(
        "Read-only research dashboard. Opening this page makes no model calls and starts no "
        "experiments. Figures read actual compatible saved artifacts; missing or legacy data "
        "stays explicitly unavailable. No combined or official verdict is presented."
    )
    st.info(
        "Research outputs are observations produced by the specified judge/grader client, "
        "not official merged rulings. Same-model evaluations are not verified ground truth."
    )
    st.caption(
        "Saved research sources are restricted to server-approved read-only locations. "
        "Synthetic demonstration figures are displayed separately and never combined with "
        "saved research data."
    )

    state = st.session_state
    _render_version_comparison(state)
    sources = research_sources.approved_sources()
    by_id = {str(source.get("id")): source for source in sources if isinstance(source, dict)}
    if by_id:
        source_ids = list(by_id)
        selected_source = st.selectbox(
            "Approved read-only research source",
            source_ids,
            key="research_source",
            format_func=lambda sid: str(by_id[sid].get("label", "Approved source")),
        )
    else:
        selected_source = None
        st.selectbox(
            "Approved read-only research source",
            ["No approved source available"],
            key="research_source",
            disabled=True,
        )
        st.caption("No approved read-only research source is configured on the server.")

    entries = {kind: [] for kind, *_ in _KINDS}
    source_label = "No approved source selected"
    missing_source = False
    if selected_source is not None:
        source = by_id.get(str(selected_source), {})
        source_label = str(source.get("label", "Approved source"))
        base = source.get("path")
        if isinstance(base, Path) and base.is_dir() and not base.is_symlink():
            entries = research_sources.discover_artifacts(base)
        else:
            missing_source = True
            st.caption(
                "Approved source directory not found. No saved artifacts were loaded from disk."
            )

    # Include the current session's real metrics artifact if one exists (no extra calls).
    if state.get("audit_artifacts", {}).get("metrics.json"):
        try:
            current_metrics = json.loads(state.audit_artifacts["metrics.json"].decode("utf-8"))
            if isinstance(current_metrics, dict):
                current_result = state.get("result") if isinstance(state.get("result"), dict) else {}
                entries["performance"].insert(0, {
                    "artifact_key": "current_session_metrics",
                    "run_name": "Current session trial",
                    "data": current_metrics,
                    "context_mode": state.get("result_mode"),
                    "context_reviewed": (
                        bool(current_result.get("reviewed"))
                        if "reviewed" in current_result else None
                    ),
                })
        except (ValueError, UnicodeDecodeError):
            pass

    demo_clicked = st.button(
        "Generate labelled synthetic mock demonstration",
        key="research_run_demo",
        help="Explicitly runs the offline MockClient pipeline and small experiments in a "
             "temporary directory. No live provider or saved run is touched.",
    )
    if demo_clicked:
        try:
            state.research_demo = build_mock_demo()
            state.research_demo_error = None
        except Exception as exc:
            state.research_demo = None
            state.research_demo_error = sanitize_error_text(str(exc), limit=300) or type(exc).__name__

    if state.get("research_demo_error"):
        st.error(f"Mock demonstration could not complete: {state.research_demo_error}")
    demo = state.get("research_demo")
    kinds = [("All", "All experiments")] + [(kind, title) for kind, _, title, _ in _KINDS]
    selected_kind = st.selectbox("Experiment view", [kind for kind, _ in kinds],
                                 format_func=dict(kinds).get, key="research_kind")
    if isinstance(demo, dict) and demo:
        st.warning(
            "Synthetic mock demonstration — generated offline with deterministic MockClient, "
            "not live model output and not empirical evidence. It is displayed separately and "
            "never combined with saved research artifacts. Artifacts are unreviewed; mock "
            "simulated review is not semantic approval, human verification was not performed, "
            "and the mock grader shares the mock generator model."
        )
        cols = st.columns(2)
        for index, (kind, _filename, title, fn) in enumerate(_KINDS):
            if kind not in demo or selected_kind not in ("All", kind):
                continue
            with cols[index % 2]:
                _display_artifact(
                    kind, title, fn, demo[kind],
                    "Synthetic mock demonstration (in-session, temporary)",
                    "Synthetic demo", "research_demo",
                    context_mode="mock", context_reviewed=False,
                )

    available = sum(len(v) for v in entries.values())
    if available:
        st.subheader("Discovered saved artifacts")
        for kind, _filename, title, fn in _KINDS:
            if selected_kind not in ("All", kind):
                continue
            kind_entries = entries[kind]
            if not kind_entries:
                continue
            if len(kind_entries) > 1:
                names = {entry["artifact_key"]: entry.get("run_name", entry["artifact_key"])
                         for entry in kind_entries}
                selected_key = st.selectbox(
                    f"Select {title} artifact",
                    list(names),
                    key=f"research_artifact_select_{kind}",
                    format_func=lambda key, names=names: f"{names.get(key, key)} · {key}",
                )
                selected_entry = next(
                    (e for e in kind_entries if e["artifact_key"] == selected_key), kind_entries[0]
                )
            else:
                selected_entry = kind_entries[0]
            _display_artifact(
                kind, title, fn, selected_entry["data"],
                source_label, selected_entry.get("run_name", "Saved run"),
                "research_saved",
                context_mode=selected_entry.get("context_mode"),
                context_reviewed=selected_entry.get("context_reviewed"),
            )
            if kind in ("stability", "order", "ablation", "persona", "facts"):
                sample = selected_entry["data"].get("sample_sizes")
                if isinstance(sample, dict):
                    st.caption(
                        "Sample sizes: total trials {total} · all judges valid {allv} · "
                        "excluded from all-judge agreement {excl} · minimum valid observations "
                        "{minv}".format(
                            total=sample.get("total_trials", "unavailable"),
                            allv=sample.get("all_judges_valid", "unavailable"),
                            excl=sample.get("excluded_from_all_agreement", "unavailable"),
                            minv=sample.get("min_valid_observations", "unavailable"),
                        )
                    )

    if not demo and not available:
        body = (
            "No compatible saved research artifacts were loaded."
            if missing_source
            else "No compatible saved research artifacts were found in the selected approved "
                 "read-only source."
        )
        empty_state(
            "No compatible research artifacts loaded",
            body + " Run the offline synthetic demonstration button above for clearly labelled "
            "synthetic charts, or select another server-approved source containing schema-v2 "
            "experiment and evaluation artifacts. Opening this page makes no model calls and "
            "no expensive experiment is started automatically.",
        )


def _render_version_comparison(state) -> None:
    """Render a session-scoped comparison without filesystem or model access."""
    st.subheader("Version Comparison")
    st.caption(
        "Controlled descriptive comparison of completed Version 1 and Version 2 "
        "trials. Synthetic and live records are never combined."
    )
    snapshots = state.get("result_history") or []
    by_version = {}
    for snapshot in snapshots:
        if not isinstance(snapshot, dict):
            continue
        version = snapshot.get("execution_version")
        if version in ("single_llm", "multi_llm") and snapshot.get("result"):
            by_version[version] = snapshot
    for version, snapshot in (state.get("version_results") or {}).items():
        if version in ("single_llm", "multi_llm") and snapshot.get("result"):
            by_version.setdefault(version, snapshot)
    if set(by_version) != {"single_llm", "multi_llm"}:
        st.info("Complete both Version 1 and Version 2 in this session to enable comparison.")
        return
    left, right = by_version["single_llm"], by_version["multi_llm"]
    left_mode = left.get("result_mode")
    right_mode = right.get("result_mode")
    if left_mode != right_mode:
        st.warning("Synthetic and live trials cannot be compared together. Run both in the same mode.")
        return
    comparison = build_comparison(left, right)
    status = comparison["comparability"]["status"]
    st.markdown(f"**Comparability:** {status}")
    missing = comparison["comparability"].get("missing", [])
    differences = comparison["comparability"].get("differences", [])
    if missing:
        st.caption("Missing provenance: " + ", ".join(missing))
    if differences:
        st.caption("Different conditions: " + ", ".join(differences))
    if status not in ("Comparable", "Partially comparable"):
        st.warning("This comparison is descriptive only and should not be interpreted as a controlled result.")

    metrics = comparison["metrics"]
    cols = st.columns(2)
    for col, version, label in zip(cols, ("version_1", "version_2"), ("Version 1", "Version 2")):
        with col:
            st.markdown(f"**{label}** · trial `{comparison['trial_ids'].get(version) or 'unavailable'}`")
            st.json({
                "requested participant models": metrics[version].get("requested_participant_model_count"),
                "verified distinct models": metrics[version].get("verified_distinct_model_count"),
                "unique agreed facts": metrics[version].get("unique_agreed_facts_cited"),
                "evidence coverage": metrics[version].get("evidence_coverage"),
                "model identity": metrics[version].get("model_identity_status"),
            })

    verdict_rows = []
    for judge in JUDGE_KEYS:
        change = comparison["verdict_changes"][judge]
        verdict_rows.append({
            "Judge": JUDGE_NAMES.get(judge, judge),
            "Version 1": change["version_1"] or "unavailable",
            "Version 2": change["version_2"] or "unavailable",
            "Changed": "Yes" if change["changed"] else "No / unavailable",
        })
    st.markdown("**Judicial verdicts (kept separate)**")
    st.dataframe(verdict_rows, hide_index=True, use_container_width=True)

    facts = []
    for fact_id in FACTS:
        facts.append({
            "Fact": fact_id,
            "Version 1": metrics["version_1"]["fact_citation_frequency"].get(fact_id, "unavailable"),
            "Version 2": metrics["version_2"]["fact_citation_frequency"].get(fact_id, "unavailable"),
        })
    st.bar_chart(facts, x="Fact", y=["Version 1", "Version 2"], color=["#739BD0", "#D27B77"])
    st.download_button("Download comparison.json", json.dumps(comparison, indent=2, sort_keys=True),
                       "comparison.json", "application/json", key="download_comparison_json")
    st.download_button("Download comparison.csv", comparison_csv(comparison),
                       "comparison.csv", "text/csv", key="download_comparison_csv")
    st.download_button("Download comparison_report.md", comparison_report(comparison),
                       "comparison_report.md", "text/markdown", key="download_comparison_report")
