"""Turn 07A failing-first regressions: dual-version model assignment and role routing.

Version 1 (`single_llm`) plays all seven participants with one explicitly selected
model. Version 2 (`multi_llm`) plays each participant with a different explicitly
selected model. Everything except participant model assignment is identical.
"""
import json

import pytest

from tribunal import routing
from tribunal.llm import LLMError, MockClient, invoke_client
from tribunal.pipeline import run_case
from tribunal.profiles import ADVOCATES, JUDGES
from tribunal.prompts import JUDGE_VARIANTS, advocate_system, judge_system
from tribunal.provenance import generator_models_from_result
from tribunal.routing import (
    EXECUTION_VERSIONS,
    PARTICIPANTS,
    REVIEWER_SLOT,
    RoutingError,
    build_assignment,
    build_routed_client,
    participant_for_route,
)

VENDOR_MODELS = {p: f"vendor/model-{i}" for i, p in enumerate(PARTICIPANTS)}


def recording_factory(calls, fail_for=()):
    def factory(participant, model, provider, options):
        if participant in fail_for:
            raise RoutingError(
                f"No credential configured for participant {participant!r}.",
                category="configuration_error", retryable=False,
            )

        class RecordingClient(MockClient):
            def complete(self, system, user, temperature=None):
                calls.append({
                    "participant": participant, "model": model, "provider": provider,
                })
                return super().complete(system, user, temperature)

        return RecordingClient()
    return factory


# ---------------------------------------------------------------------------
# The shared model-assignment contract
# ---------------------------------------------------------------------------

def test_single_llm_version_assigns_one_model_to_all_seven_participants():
    assert EXECUTION_VERSIONS == ("single_llm", "multi_llm")
    assignment = build_assignment("single_llm", model="vendor/one-model")
    assert assignment.version == "single_llm"
    assert tuple(assignment.models) == PARTICIPANTS
    assert len(assignment.models) == 7
    assert set(assignment.models.values()) == {"vendor/one-model"}
    assert assignment.distinct_models == ("vendor/one-model",)
    record = assignment.to_record()
    assert record["execution_version"] == "single_llm"
    assert record["participant_models"] == assignment.models
    assert record["distinct_participant_models"] == 1


def test_multi_llm_version_assigns_seven_distinct_models():
    assignment = build_assignment("multi_llm", models=dict(VENDOR_MODELS))
    assert assignment.version == "multi_llm"
    assert tuple(assignment.models) == PARTICIPANTS
    assert len(assignment.models) == 7
    assert len(set(assignment.models.values())) == 7
    assert assignment.to_record()["distinct_participant_models"] == 7
    assert assignment.to_record()["participant_models"] == VENDOR_MODELS


def test_multi_llm_rejects_duplicate_participant_models():
    models = dict(VENDOR_MODELS)
    models["arendt"] = models["kant"]
    with pytest.raises(RoutingError) as excinfo:
        build_assignment("multi_llm", models=models)
    assert "duplicate" in str(excinfo.value).lower()
    assert excinfo.value.category == "configuration_error"


def test_multi_llm_rejects_missing_and_unknown_participant_assignments():
    missing = dict(VENDOR_MODELS)
    missing.pop("mill")
    with pytest.raises(RoutingError) as excinfo:
        build_assignment("multi_llm", models=missing)
    assert "missing" in str(excinfo.value).lower()
    assert "mill" in str(excinfo.value)

    unknown = dict(VENDOR_MODELS)
    unknown["viserion"] = "vendor/model-x"
    with pytest.raises(RoutingError) as excinfo:
        build_assignment("multi_llm", models=unknown)
    assert "unknown" in str(excinfo.value).lower()
    assert "viserion" in str(excinfo.value)

    with pytest.raises(RoutingError):
        build_assignment("multi_llm")
    with pytest.raises(RoutingError):
        build_assignment("single_llm")
    with pytest.raises(RoutingError):
        build_assignment("both_versions", model="vendor/one-model")


def test_malformed_model_identifiers_are_rejected():
    malformed = (
        "", "   ", "has space", "line\nbreak", '"quoted"', "semi;colon",
        "-leading-dash", "x" * 201, None, 123, True, ["vendor/model"],
        {"model": "vendor/model"}, "vendor/model.", "..",
    )
    for value in malformed:
        with pytest.raises(RoutingError):
            build_assignment("single_llm", model=value)
        with pytest.raises(RoutingError):
            build_assignment(
                "multi_llm",
                models={p: (value if p == "jon" else f"vendor/model-{i}")
                        for i, p in enumerate(PARTICIPANTS)},
            )


def test_automatic_routing_identifiers_are_rejected():
    automatic = (
        "openrouter/free", "openrouter/auto", "auto", "AUTO", "auto-router",
        "vendor/auto-router", "default", "latest", "best", "any", "random",
        "router", "*", "vendor/free",
    )
    for value in automatic:
        with pytest.raises(RoutingError) as excinfo:
            build_assignment("single_llm", model=value)
        assert "automatic routing" in str(excinfo.value).lower(), excinfo.value
    # A fixed vendor/model:free variant pins one model and stays allowed.
    fixed = build_assignment("single_llm", model="vendor/model:free")
    assert fixed.models["jon"] == "vendor/model:free"
    # One automatic id anywhere in a multi assignment is rejected.
    with pytest.raises(RoutingError):
        build_assignment(
            "multi_llm",
            models={p: ("openrouter/free" if p == "arendt" else f"vendor/model-{i}")
                    for i, p in enumerate(PARTICIPANTS)},
        )


def test_participant_provider_families_may_not_mix_mock_and_live():
    with pytest.raises(RoutingError) as excinfo:
        build_assignment(
            "multi_llm",
            models=dict(VENDOR_MODELS),
            providers={"jon": "mock", "kant": "gemini"},
        )
    assert "provider" in str(excinfo.value).lower()


# ---------------------------------------------------------------------------
# Role-based model routing
# ---------------------------------------------------------------------------

def test_participant_for_route_covers_advocates_judges_and_reviewer_lane():
    assert participant_for_route(("advocate", "jon")) == "jon"
    assert participant_for_route(("advocate", "grey_worm")) == "grey_worm"
    assert participant_for_route(("judge", "kant")) == "kant"
    assert participant_for_route(("judge", "arendt")) == "arendt"
    assert participant_for_route(("grader", "pack")) is None
    assert participant_for_route(("grader", "persona")) is None
    assert participant_for_route(None) is None
    assert participant_for_route(("advocate", "unknown")) is None


def test_model_assignment_does_not_alter_role_prompts():
    baseline_advocates = {k: advocate_system(k, p) for k, p in ADVOCATES.items()}
    baseline_judges = {
        (k, variant): judge_system(k, p, variant)
        for k, p in JUDGES.items() for variant in JUDGE_VARIANTS
    }
    single = build_assignment("single_llm", model="vendor/one-model")
    multi = build_assignment("multi_llm", models=dict(VENDOR_MODELS))
    calls = []
    build_routed_client(single, client_factory=recording_factory(calls))
    build_routed_client(multi, client_factory=recording_factory(calls),
                        reviewer_model="vendor/reviewer")

    assert {k: advocate_system(k, p) for k, p in ADVOCATES.items()} == baseline_advocates
    assert {
        (k, variant): judge_system(k, p, variant)
        for k, p in JUDGES.items() for variant in JUDGE_VARIANTS
    } == baseline_judges
    for text in list(baseline_advocates.values()) + list(baseline_judges.values()):
        assert "vendor/one-model" not in text
        assert "vendor/model-0" not in text
        assert "vendor/reviewer" not in text
        assert "[ROLE:" not in text


def test_reviewer_configuration_stays_out_of_the_participant_assignment():
    assignment = build_assignment("multi_llm", models=dict(VENDOR_MODELS))
    assert "reviewer" not in assignment.models
    assert len(set(assignment.models.values())) == 7
    calls = []
    client = build_routed_client(
        assignment, client_factory=recording_factory(calls),
        reviewer_model="vendor/reviewer",
    )
    assert client.reviewer_model == "vendor/reviewer"
    assert client.reviewer_model not in assignment.models
    assert REVIEWER_SLOT not in assignment.models
    invoke_client(client, ("grader", "pack"), "review system", "review user")
    invoke_client(client, ("advocate", "jon"), "system", "user")
    assert calls[-2]["participant"] == REVIEWER_SLOT
    assert calls[-2]["model"] == "vendor/reviewer"
    assert calls[-1]["participant"] == "jon"
    assert calls[-1]["model"] == VENDOR_MODELS["jon"]


def test_single_llm_reviewer_defaults_to_the_single_selected_model():
    assignment = build_assignment("single_llm", model="vendor/one-model")
    calls = []
    client = build_routed_client(assignment, client_factory=recording_factory(calls))
    assert client.reviewer_model == "vendor/one-model"
    invoke_client(client, ("grader", "pack"), "system", "user")
    assert calls[-1]["participant"] == REVIEWER_SLOT
    assert calls[-1]["model"] == "vendor/one-model"


def test_multi_llm_requires_an_explicit_reviewer_model():
    assignment = build_assignment("multi_llm", models=dict(VENDOR_MODELS))
    with pytest.raises(RoutingError) as excinfo:
        build_routed_client(assignment, client_factory=recording_factory([]))
    assert "reviewer" in str(excinfo.value).lower()


def test_participant_client_build_failure_is_not_silently_replaced():
    assignment = build_assignment("multi_llm", models=dict(VENDOR_MODELS))
    with pytest.raises(RoutingError) as excinfo:
        build_routed_client(
            assignment,
            client_factory=recording_factory([], fail_for=("mill",)),
            reviewer_model="vendor/reviewer",
        )
    assert "mill" in str(excinfo.value)
    assert excinfo.value.category == "configuration_error"


def test_unexpected_responding_model_is_detected_and_can_stop_the_call():
    from tribunal import llm as llm_module

    assignment = build_assignment("single_llm", model="vendor/expected")

    class MisreportingClient(MockClient):
        def complete(self, system, user, temperature=None):
            content = super().complete(system, user, temperature)
            llm_module._notify_response(content, {"model": "vendor/something-else"})
            return content

    def factory(participant, model, provider, options):
        return MisreportingClient()

    strict = build_routed_client(assignment, client_factory=factory,
                                 identity_source="provider_reported",
                                 enforce_model_identity=True)
    with pytest.raises(LLMError) as excinfo:
        invoke_client(strict, ("advocate", "jon"), "system", "user")
    assert excinfo.value.category == "model_identity_mismatch"

    lenient = build_routed_client(assignment, client_factory=factory,
                                  identity_source="provider_reported",
                                  enforce_model_identity=False)
    content = invoke_client(lenient, ("advocate", "jon"), "system", "user")
    assert content
    report = lenient.identity_report()
    assert report["checked"] == 1
    assert report["mismatches"] == 1
    violation = report["violations"][0]
    assert violation["participant"] == "jon"
    assert violation["requested_model"] == "vendor/expected"
    assert violation["responding_model"] == "vendor/something-else"
    assert violation["status"] == "mismatch"


def test_matching_responding_model_is_recorded_as_a_match():
    from tribunal import llm as llm_module

    assignment = build_assignment("single_llm", model="vendor/expected")

    class ConfirmingClient(MockClient):
        def complete(self, system, user, temperature=None):
            content = super().complete(system, user, temperature)
            llm_module._notify_response(content, {"model": "vendor/expected"})
            return content

    client = build_routed_client(
        assignment, client_factory=lambda *a, **k: ConfirmingClient(),
        identity_source="provider_reported",
    )
    invoke_client(client, ("judge", "kant"), "system", "user")
    report = client.identity_report()
    assert report["checked"] == 1
    assert report["mismatches"] == 0
    assert report["violations"] == []


# ---------------------------------------------------------------------------
# End-to-end offline runs
# ---------------------------------------------------------------------------

def test_single_llm_routed_mock_run_assigns_one_model_to_every_participant(tmp_path):
    assignment = build_assignment("single_llm", model="mock:single-model")
    client = build_routed_client(
        assignment, client_factory=lambda *a, **k: MockClient(),
    )
    results = run_case(client, client, tmp_path / "run", seed=0)
    assert results["reviewed"] is True
    routing = results["model_routing"]
    assert routing["execution_version"] == "single_llm"
    assert routing["distinct_participant_models"] == 1
    assert set(routing["participant_models"]) == set(PARTICIPANTS)
    assert routing["reviewer_model"] == "mock:single-model"
    for group in ("advocates", "judges"):
        for record in results[group].values():
            assert record["model"] == "mock:single-model"
    lines = [
        json.loads(line) for line in
        (tmp_path / "run" / "call_log.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert lines
    assert {line["requested_model"] for line in lines} == {"mock:single-model"}
    assert {line["agent"] for line in lines if line["stage"] == "advocate"} == set(
        ADVOCATES
    )
    assert {line["agent"] for line in lines if line["stage"] == "judge"} == set(JUDGES)


def test_multi_llm_routed_mock_run_routes_each_participant_and_the_reviewer(tmp_path):
    assignment = build_assignment("multi_llm", models=dict(VENDOR_MODELS))
    client = build_routed_client(
        assignment, client_factory=lambda *a, **k: MockClient(),
        reviewer_model="vendor/reviewer",
    )
    results = run_case(client, client, tmp_path / "run", seed=0, shuffle=True)
    routing = results["model_routing"]
    assert routing["execution_version"] == "multi_llm"
    assert routing["participant_models"] == VENDOR_MODELS
    assert routing["distinct_participant_models"] == 7
    assert routing["reviewer_model"] == "vendor/reviewer"
    assert routing["identity_violations"] == []

    lines = [
        json.loads(line) for line in
        (tmp_path / "run" / "call_log.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    requested_by_agent = {
        line["agent"]: line["requested_model"] for line in lines
        if line["stage"] in ("advocate", "judge")
    }
    assert requested_by_agent == VENDOR_MODELS
    review_lines = [line for line in lines if line["stage"] == "pack_review"]
    assert review_lines
    assert {line["requested_model"] for line in review_lines} == {"vendor/reviewer"}
    assert {line["requested_model"] for line in lines} == (
        set(VENDOR_MODELS.values()) | {"vendor/reviewer"}
    )

    assert results["generator_models"]["advocates"] == {
        k: VENDOR_MODELS[k] for k in ADVOCATES
    }
    assert results["generator_models"]["judges"] == {
        k: VENDOR_MODELS[k] for k in JUDGES
    }
    assert sorted(generator_models_from_result(results)) == sorted(
        list(VENDOR_MODELS.values()) + ["vendor/reviewer"]
    )
    assert set(results["provider_config"]) == {"advocates", "judges"}
    assert results["provider_config"]["advocates"]["participant_models"] == VENDOR_MODELS


def test_case_report_renders_routing_only_for_routed_runs(tmp_path):
    from tribunal.report import render_case_report

    routed_assignment = build_assignment("multi_llm", models=dict(VENDOR_MODELS))
    routed_client = build_routed_client(
        routed_assignment, client_factory=lambda *a, **k: MockClient(),
        reviewer_model="vendor/reviewer",
    )
    routed = run_case(routed_client, routed_client, tmp_path / "routed", seed=0)
    routed_report = render_case_report(routed)
    assert "## Model routing (participant model assignment only)" in routed_report
    assert "`multi_llm`" in routed_report
    assert "- arendt: `vendor/model-6`" in routed_report
    assert "`vendor/reviewer`" in routed_report
    assert "0 unexpected" in routed_report

    from tribunal.llm import make_client

    plain_client = make_client("mock")
    plain = run_case(plain_client, plain_client, tmp_path / "plain", seed=0)
    plain_report = render_case_report(plain)
    assert "## Model routing" not in plain_report
    assert f"- Advocate model: `{plain['advocate_model']}`" in plain_report
    assert f"- Judge model: `{plain['judge_model']}`" in plain_report


def test_historical_configuration_and_plain_runs_remain_compatible(tmp_path):
    from tribunal.llm import LLMConfig, make_client

    client = make_client("mock")
    results = run_case(client, client, tmp_path / "plain", seed=0)
    assert "model_routing" not in results
    assert results["schema_version"] == 2
    assert results["advocate_model"] == client.model
    assert results["judge_model"] == client.model
    assert results["generator_models"] == {"advocates": client.model,
                                           "judges": client.model}
    assert set(results["provider_config"]) == {"advocates", "judges"}
    assert "participant_models" not in results["provider_config"]["advocates"]

    cfg = LLMConfig.from_env(provider="openai", model="legacy-model",
                             base_url="https://endpoint.example/v1",
                             api_key="test-key-not-a-real-secret")
    assert cfg.model == "legacy-model"
    assert cfg.provider == "openai"
    assert "test-key-not-a-real-secret" not in repr(cfg)
    assert "test-key-not-a-real-secret" not in json.dumps(cfg.snapshot())


def test_cli_run_supports_both_versions_offline(tmp_path, capsys):
    from tribunal.cli import main

    single_out = tmp_path / "single"
    code = main([
        "run", "--provider", "mock", "--execution-version", "single_llm",
        "--model", "mock:cli-single", "--out", str(single_out),
    ])
    assert code == 0
    single_runs = sorted(single_out.iterdir())
    assert len(single_runs) == 1
    single = json.loads((single_runs[0] / "results.json").read_text(encoding="utf-8"))
    assert single["model_routing"]["execution_version"] == "single_llm"
    assert single["model_routing"]["distinct_participant_models"] == 1

    multi_out = tmp_path / "multi"
    args = [
        "run", "--provider", "mock", "--execution-version", "multi_llm",
        "--reviewer-model", "mock:cli-reviewer", "--out", str(multi_out),
    ]
    for i, participant in enumerate(routing.PARTICIPANTS):
        args += [f"--model-{participant}", f"mock:cli-{participant}-{i}"]
    assert main(args) == 0
    multi_runs = sorted(multi_out.iterdir())
    assert len(multi_runs) == 1
    multi = json.loads((multi_runs[0] / "results.json").read_text(encoding="utf-8"))
    assert multi["model_routing"]["execution_version"] == "multi_llm"
    assert multi["model_routing"]["distinct_participant_models"] == 7
    assert multi["model_routing"]["reviewer_model"] == "mock:cli-reviewer"
    assert set(multi["model_routing"]["participant_models"]) == set(PARTICIPANTS)
    assert "error" not in capsys.readouterr().out.lower()


def test_cli_rejects_partial_multi_llm_configuration(tmp_path, capsys):
    from tribunal.cli import main

    code = main([
        "run", "--provider", "mock", "--execution-version", "multi_llm",
        "--model-kant", "mock:kant-only", "--out", str(tmp_path / "partial"),
    ])
    assert code == 1
    err = capsys.readouterr().err.lower()
    assert "missing" in err
    assert not (tmp_path / "partial").exists()
