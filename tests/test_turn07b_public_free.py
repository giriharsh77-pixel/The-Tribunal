"""Turn 07B failing-first regressions: free-only dual-version execution.

Version 1 (`single_llm`) plays all seven participants with one explicitly
configured fixed `vendor/model:free` identifier. Version 2 (`multi_llm`) plays
each participant with a different fixed `vendor/model:free` identifier. Both run
through the same public OpenRouter free lane, share one trial lease/limiter/
budget/deadline/cooldown/backoff, and keep every other part of the pipeline
identical.
"""
import inspect
import json
import threading

import pytest

from tribunal import public_free
from tribunal.llm import MockClient, _ACTIVE_ROUTE
from tribunal.pipeline import run_case
from tribunal.profiles import ADVOCATES, JUDGES
from tribunal.prompts import advocate_system, judge_system
from tribunal.routing import (
    EXECUTION_VERSIONS,
    PARTICIPANTS,
    RoutedClient,
    RoutingError,
    build_assignment,
    build_routed_client,
    canonical_model_identity,
)


PARTICIPANT_KEYS = {
    "jon": "TRIBUNAL_PUBLIC_MODEL_JON",
    "tyrion": "TRIBUNAL_PUBLIC_MODEL_TYRION",
    "daenerys": "TRIBUNAL_PUBLIC_MODEL_DAENERYS",
    "grey_worm": "TRIBUNAL_PUBLIC_MODEL_GREY_WORM",
    "kant": "TRIBUNAL_PUBLIC_MODEL_KANT",
    "mill": "TRIBUNAL_PUBLIC_MODEL_MILL",
    "arendt": "TRIBUNAL_PUBLIC_MODEL_ARENDT",
}
SINGLE_KEY = "TRIBUNAL_PUBLIC_SINGLE_MODEL"
REVIEWER_KEY = "TRIBUNAL_PUBLIC_REVIEWER_MODEL"

BASE = {"TRIBUNAL_PUBLIC_FREE_ENABLED": "true", "OPENROUTER_API_KEY": "fake-public-only"}
SINGLE_MODEL = "vendor/one-model:free"
REVIEWER_MODEL = "vendor/reviewer:free"
FREE_MODELS = {p: f"vendor/model-{i}:free" for i, p in enumerate(PARTICIPANTS)}
MULTI = {PARTICIPANT_KEYS[p]: FREE_MODELS[p] for p in PARTICIPANTS}


def _single(**extra):
    settings = dict(BASE)
    settings[SINGLE_KEY] = SINGLE_MODEL
    settings[REVIEWER_KEY] = REVIEWER_MODEL
    settings.update(extra)
    return settings


def _multi(**extra):
    settings = dict(BASE)
    settings.update(MULTI)
    settings[REVIEWER_KEY] = REVIEWER_MODEL
    settings.update(extra)
    return settings


def _missing_multi(drop):
    settings = dict(_multi())
    settings.pop(PARTICIPANT_KEYS[drop], None)
    return settings


@pytest.fixture(autouse=True)
def _fresh_quota(monkeypatch):
    monkeypatch.setattr(public_free, "quota", public_free.PublicQuota())


class _FakeResponse:
    def __init__(self, status, payload, headers=None):
        self.status = status
        self.payload = payload
        self.headers = headers or {}

    def getheader(self, name):
        return self.headers.get(name)

    def read(self, size):
        if self.payload is None:
            return b""
        return json.dumps(self.payload).encode()


def install_http(monkeypatch, *, status=200, respond_with=None, headers=None):
    """Route every outbound OpenRouter call to a deterministic local responder."""
    payloads = []

    class Connection:
        def __init__(self, host, timeout=None, **kwargs):
            assert host == "openrouter.ai"

        def request(self, method, path, body, request_headers=None):
            payload = json.loads(body)
            payloads.append(payload)
            system, user = [m["content"] for m in payload["messages"]]
            if _ACTIVE_ROUTE.get() is None:
                token = _ACTIVE_ROUTE.set(("advocate", "jon"))
                try:
                    content = MockClient().complete(system, user)
                finally:
                    _ACTIVE_ROUTE.reset(token)
            else:
                content = MockClient().complete(system, user)
            model = respond_with(payload) if respond_with else payload["model"]
            self.response = _FakeResponse(
                status,
                None if status != 200 else {
                    "choices": [{"message": {"content": content}}],
                    "model": model,
                    "usage": {"prompt_tokens": 11, "completion_tokens": 7,
                              "total_tokens": 18},
                },
                headers,
            )

        def getresponse(self):
            return self.response

        def close(self):
            pass

    monkeypatch.setattr(public_free, "HTTPSConnection", Connection)
    return payloads


def _confirming_factory(calls):
    """A routed participant client that always reports the model it was assigned."""
    from tribunal import llm as llm_module

    def factory(participant, model, provider, options):
        class Confirming(MockClient):
            def complete(self, system, user, temperature=None):
                calls.append({"participant": participant, "model": model})
                content = super().complete(system, user, temperature)
                observer = llm_module._ACTIVE_OBSERVER.get()
                reported = getattr(observer, "expected_model", None) or model
                llm_module._notify_response(content, {"model": reported})
                return content

        return Confirming()

    return factory


# ---------------------------------------------------------------------------
# 2. Server-side model configuration
# ---------------------------------------------------------------------------

def test_version1_requires_exactly_one_participant_model():
    cfg = public_free.Settings.load(_single(), env={}, version="single_llm")
    assert cfg.version == "single_llm"
    assert cfg.models == {p: SINGLE_MODEL for p in PARTICIPANTS}
    assert cfg.reviewer_model == REVIEWER_MODEL
    assert cfg.assignment("single_llm").distinct_models == (SINGLE_MODEL,)

    with pytest.raises(public_free.PublicError) as excinfo:
        public_free.Settings.load(dict(BASE, **{REVIEWER_KEY: REVIEWER_MODEL}),
                                  env={}, version="single_llm")
    assert SINGLE_KEY in str(excinfo.value)
    assert excinfo.value.readiness == "Configuration required"


def test_version2_requires_exactly_seven_distinct_free_models():
    cfg = public_free.Settings.load(_multi(), env={}, version="multi_llm")
    assert cfg.version == "multi_llm"
    assert cfg.models == FREE_MODELS
    assert len(set(cfg.models.values())) == 7

    with pytest.raises(public_free.PublicError) as excinfo:
        public_free.Settings.load(_missing_multi("mill"), env={}, version="multi_llm")
    assert "mill" in str(excinfo.value)

    duplicated = dict(_multi())
    duplicated[PARTICIPANT_KEYS["arendt"]] = FREE_MODELS["kant"]
    with pytest.raises(public_free.PublicError) as excinfo:
        public_free.Settings.load(duplicated, env={}, version="multi_llm")
    assert "distinct" in str(excinfo.value)

    with pytest.raises(public_free.PublicError) as excinfo:
        public_free.Settings.load(dict(BASE, **{SINGLE_KEY: SINGLE_MODEL,
                                               REVIEWER_KEY: REVIEWER_MODEL}),
                                  env={}, version="multi_llm")
    assert PARTICIPANT_KEYS["jon"] in str(excinfo.value)


def test_version1_stays_ready_while_version2_configuration_is_incomplete():
    secrets = _single()
    report = public_free.version_readiness(secrets, confirmed=True, env={})
    assert set(report) == set(EXECUTION_VERSIONS)
    assert report["single_llm"]["ready"] is True
    assert report["single_llm"]["status"] == "Ready"
    assert report["multi_llm"]["ready"] is False
    assert report["multi_llm"]["status"] == "Configuration required"

    status, _ = public_free.readiness(secrets, confirmed=True, env={},
                                      version="single_llm")
    assert status == "Ready"


@pytest.mark.parametrize("value,fragment", [
    ("vendor/paid", "free"),
    ("openrouter/free", "free"),
    ("auto", "routing"),
    ("vendor/model", "free"),
    ("bad model", "malformed"),
    ("replace-with-vendor/model:free", "placeholder"),
    ("example-vendor/example-model:free", "placeholder"),
    ("*", "routing"),
])
def test_version_configuration_rejects_paid_automatic_malformed_and_placeholder_ids(
        value, fragment):
    secrets = dict(_single())
    secrets[SINGLE_KEY] = value
    with pytest.raises(public_free.PublicError) as excinfo:
        public_free.Settings.load(secrets, env={}, version="single_llm")
    assert fragment in str(excinfo.value).lower()

    secrets = dict(_multi())
    secrets[PARTICIPANT_KEYS["kant"]] = value
    with pytest.raises(public_free.PublicError):
        public_free.Settings.load(secrets, env={}, version="multi_llm")


def test_reviewer_configuration_is_explicit_and_identical_between_versions():
    single = public_free.Settings.load(_single(), env={}, version="single_llm")
    multi = public_free.Settings.load(_multi(), env={}, version="multi_llm")
    assert single.reviewer_model == multi.reviewer_model == REVIEWER_MODEL
    assert REVIEWER_MODEL not in single.models.values()
    assert REVIEWER_MODEL not in multi.models.values()

    with pytest.raises(public_free.PublicError) as excinfo:
        secrets = dict(_multi())
        secrets.pop(REVIEWER_KEY)
        public_free.Settings.load(secrets, env={}, version="multi_llm")
    assert REVIEWER_KEY in str(excinfo.value)


def test_settings_never_accept_a_browser_supplied_model_override():
    for fn in (public_free.public_trial, public_free.readiness,
               public_free.version_readiness):
        assert "model" not in inspect.signature(fn).parameters
    from tribunal.ui import state
    assert "model" not in inspect.signature(state.execute_trial).parameters
    assert "execution_version" in inspect.signature(state.execute_trial).parameters


def test_settings_repr_omits_the_api_key():
    cfg = public_free.Settings.load(_single(), env={}, version="single_llm")
    assert "fake-public-only" not in repr(cfg)
    assert cfg.key == "fake-public-only"


def test_arbitrary_endpoint_is_rejected_for_both_versions():
    for version in EXECUTION_VERSIONS:
        with pytest.raises(public_free.PublicError, match="endpoint"):
            public_free.Settings.load(
                _single(**{"TRIBUNAL_BASE_URL": "https://evil.example/v1"}),
                env={}, version=version,
            )


# ---------------------------------------------------------------------------
# 3. Routing integration through the public free lane
# ---------------------------------------------------------------------------

def test_public_trial_builds_role_specific_clients_through_the_routing_layer():
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        assert isinstance(client, RoutedClient)
        assert client.assignment.version == "multi_llm"
        assert client.reviewer_model == REVIEWER_MODEL
        for participant in PARTICIPANTS:
            participant_client = client.participant_client(participant)
            assert participant_client.model == FREE_MODELS[participant]
            assert participant_client.provider == "openrouter"
            assert participant_client.execution_mode == "live"
        assert client.reviewer_client.model == REVIEWER_MODEL


def test_public_single_version_routes_one_model_to_all_seven_and_the_reviewer(
        monkeypatch, tmp_path):
    payloads = install_http(monkeypatch)
    with public_free.public_trial(_single(), confirmed=True, cooldown_until=0,
                                  env={}, version="single_llm") as client:
        results = run_case(client, client, tmp_path / "run", seed=0)
    assert results["model_routing"]["execution_version"] == "single_llm"
    assert results["model_routing"]["distinct_participant_models"] == 1
    participant_payloads = [p for p in payloads if p["model"] != REVIEWER_MODEL]
    assert participant_payloads
    assert {p["model"] for p in participant_payloads} == {SINGLE_MODEL}
    assert {p["model"] for p in payloads} == {SINGLE_MODEL, REVIEWER_MODEL}
    assert len(payloads) == 14


def test_public_multi_version_routes_every_participant_and_the_reviewer(
        monkeypatch, tmp_path):
    payloads = install_http(monkeypatch)
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        results = run_case(client, client, tmp_path / "run", seed=0, shuffle=True)

    routing = results["model_routing"]
    assert routing["execution_version"] == "multi_llm"
    assert routing["participant_models"] == FREE_MODELS
    assert routing["distinct_participant_models"] == 7
    assert routing["reviewer_model"] == REVIEWER_MODEL

    lines = [
        json.loads(line) for line in
        (tmp_path / "run" / "call_log.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    requested_by_agent = {
        line["agent"]: line["requested_model"] for line in lines
        if line["stage"] in ("advocate", "judge")
    }
    assert requested_by_agent == FREE_MODELS
    review_lines = [line for line in lines if line["stage"] == "pack_review"]
    assert review_lines
    assert {line["requested_model"] for line in review_lines} == {REVIEWER_MODEL}
    assert {p["model"] for p in payloads} == set(FREE_MODELS.values()) | {REVIEWER_MODEL}


def test_repairs_and_retries_keep_the_assigned_participant_model():
    assignment = build_assignment("multi_llm", models=dict(
        {p: f"vendor/model-{i}" for i, p in enumerate(PARTICIPANTS)}
    ))
    calls = []

    def factory(participant, model, provider, options):
        state = {"attempts": 0}

        class Flaky(MockClient):
            def complete(self, system, user, temperature=None):
                state["attempts"] += 1
                calls.append({"participant": participant, "model": model})
                if participant == "jon" and state["attempts"] == 1:
                    return '{"position": "no other field"}'
                return super().complete(system, user, temperature)

        return Flaky()

    client = build_routed_client(assignment, client_factory=factory,
                                 reviewer_model="vendor/reviewer")
    from tribunal.pipeline import run_advocate
    result = run_advocate(client, "jon", max_retries=1)
    assert result["ok"] is True
    jon_calls = [c for c in calls if c["participant"] == "jon"]
    assert len(jon_calls) >= 2
    assert {c["model"] for c in jon_calls} == {assignment.models["jon"]}


def test_prompt_parity_between_public_versions(monkeypatch, tmp_path):
    install_http(monkeypatch)
    with public_free.public_trial(_single(), confirmed=True, cooldown_until=0,
                                  env={}, version="single_llm") as single_client:
        single = run_case(single_client, single_client, tmp_path / "v1", seed=0)
    public_free.quota.requests.clear()
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as multi_client:
        multi = run_case(multi_client, multi_client, tmp_path / "v2", seed=0)

    assert single["prompt_version"] == multi["prompt_version"]
    assert single["prompt_hashes"] == multi["prompt_hashes"]
    baseline_advocates = {k: advocate_system(k, p) for k, p in ADVOCATES.items()}
    assert {k: advocate_system(k, p) for k, p in ADVOCATES.items()} == baseline_advocates
    assert multi["model_routing"]["participant_models"] == FREE_MODELS
    assert single["model_routing"]["participant_models"] == {
        p: SINGLE_MODEL for p in PARTICIPANTS
    }
    for text in list(baseline_advocates.values()):
        assert SINGLE_MODEL not in text
        assert FREE_MODELS["jon"] not in text
        assert REVIEWER_MODEL not in text


def test_no_hidden_model_substitution_on_failure(monkeypatch, tmp_path):
    install_http(monkeypatch, status=429, headers={"Retry-After": "120"})
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        with pytest.raises(Exception):
            run_case(client, client, tmp_path / "run", seed=0)
    assert public_free.quota.blocked_until > 0


# ---------------------------------------------------------------------------
# 4. Free-only cost protection: one shared trial
# ---------------------------------------------------------------------------

def test_all_public_clients_share_one_lease_budget_and_deadline():
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        trials = {id(client.participant_client(p).trial) for p in PARTICIPANTS}
        trials.add(id(client.reviewer_client.trial))
        assert len(trials) == 1
        assert client.used == 0
        deadlines = {client.participant_client(p).deadline for p in PARTICIPANTS}
        deadlines.add(client.reviewer_client.deadline)
        assert len(deadlines) == 1
        assert deadlines.pop() <= client.trial.deadline

        public_free.quota.reserve(client.participant_client("jon"))
        assert client.used == 1
        for participant in PARTICIPANTS:
            assert client.participant_client(participant).used == 1
        assert client.reviewer_client.used == 1


def test_shared_request_window_is_not_multiplied_by_seven_clients():
    secrets = _multi(**{"TRIBUNAL_PUBLIC_MAX_CALLS": "60"})
    with public_free.public_trial(secrets, confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        for i in range(15):
            public_free.quota.reserve(
                client.participant_client(PARTICIPANTS[i % len(PARTICIPANTS)])
            )
        with pytest.raises(public_free.PublicError, match="Quota exhausted"):
            public_free.quota.reserve(
                client.reviewer_client,
                wait=lambda _: (_ for _ in ()).throw(
                    public_free.PublicError("Quota exhausted", "Quota exhausted: test nonblocking wait")
                ),
            )


def test_concurrent_reservations_are_atomic_across_participants():
    secrets = _multi(**{"TRIBUNAL_PUBLIC_MAX_CALLS": "60"})
    errors = []

    with public_free.public_trial(secrets, confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        def reserve(participant):
            try:
                for _ in range(2):
                    public_free.quota.reserve(client.participant_client(participant))
            except Exception as exc:  # pragma: no cover - surfaced by assertion
                errors.append(exc)

        threads = [
            threading.Thread(target=reserve, args=(p,)) for p in PARTICIPANTS
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert errors == []
        assert client.used == 2 * len(PARTICIPANTS)


def test_lease_is_released_on_success_failure_and_unexpected_exception():
    with public_free.public_trial(_single(), confirmed=True, cooldown_until=0,
                                  env={}, version="single_llm"):
        pass
    assert public_free.quota.active is None

    with pytest.raises(RuntimeError, match="boom"):
        with public_free.public_trial(_single(), confirmed=True, cooldown_until=0,
                                      env={}, version="single_llm"):
            raise RuntimeError("boom")
    assert public_free.quota.active is None

    with pytest.raises(public_free.PublicError):
        with public_free.public_trial(_single(), confirmed=False, cooldown_until=0,
                                      env={}, version="single_llm"):
            pytest.fail("unconfirmed")
    assert public_free.quota.active is None


def test_http_429_backoff_blocks_every_participant_not_only_the_caller(
        monkeypatch):
    install_http(monkeypatch, status=429, headers={"Retry-After": "90"})
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        with pytest.raises(public_free.PublicError, match="Quota exhausted"):
            client.participant_client("kant").complete("s", "u")
        assert public_free.quota.blocked_until > 0
        with pytest.raises(public_free.PublicError):
            public_free.quota.reserve(
                client.participant_client("jon"),
                wait=lambda _: (_ for _ in ()).throw(
                    public_free.PublicError("Quota exhausted", "Quota exhausted: test backoff")
                ),
            )


def test_trial_deadline_is_shared_and_cooldown_is_reported():
    secrets = _multi()
    with public_free.public_trial(secrets, confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        assert client.deadline <= client.trial.deadline
        snapshot = client.quota_report()
        assert snapshot["scope"] == "one_shared_public_trial"
        assert snapshot["max_model_calls"] == 24
        assert snapshot["outbound_requests"] == 0
    status, reason = public_free.readiness(secrets, confirmed=True, env={},
                                           cooldown_until=10 ** 12,
                                           version="multi_llm")
    assert status == "Temporarily unavailable"
    assert "cooldown" in reason.lower()


# ---------------------------------------------------------------------------
# 5. Model identity verification
# ---------------------------------------------------------------------------

def test_canonical_identity_collapses_variant_suffixes_case_and_aliases(monkeypatch):
    assert canonical_model_identity("vendor/Model:free") == canonical_model_identity(
        "vendor/model"
    )
    assert canonical_model_identity("vendor/model:nitro") == "vendor/model"
    assert canonical_model_identity("vendor//model") == "vendor/model"
    assert canonical_model_identity("vendor/model:free") != canonical_model_identity(
        "vendor/other-model"
    )
    monkeypatch.setattr(
        routing_module(), "MODEL_ALIAS_MAP",
        dict(routing_module().MODEL_ALIAS_MAP, **{"vendor/alias": "vendor/model"}),
    )
    assert canonical_model_identity("vendor/alias") == canonical_model_identity(
        "vendor/model"
    )


def routing_module():
    from tribunal import routing
    return routing


def test_multi_llm_rejects_canonically_equivalent_participant_models():
    from tribunal import routing
    models = {p: f"vendor/model-{i}" for i, p in enumerate(PARTICIPANTS)}
    models["arendt"] = models["kant"] + ":free"
    with pytest.raises(RoutingError) as excinfo:
        routing.build_assignment("multi_llm", models=models)
    assert "duplicate" in str(excinfo.value).lower()
    assert "underlying" in str(excinfo.value).lower()


def test_multi_llm_rejects_known_equivalent_aliases(monkeypatch):
    from tribunal import routing
    models = {p: f"vendor/model-{i}" for i, p in enumerate(PARTICIPANTS)}
    models["arendt"] = "vendor/alias-of-kant"
    monkeypatch.setattr(
        routing, "MODEL_ALIAS_MAP",
        dict(routing.MODEL_ALIAS_MAP, **{"vendor/alias-of-kant": models["kant"]}),
    )
    with pytest.raises(RoutingError) as excinfo:
        routing.build_assignment("multi_llm", models=models)
    assert "duplicate" in str(excinfo.value).lower()


def _routed(identity_source="provider_reported", enforce=None, reported=None,
            assignment=None, reviewer_model=None):
    assignment = assignment or build_assignment(
        "single_llm", model="vendor/expected"
    )

    def factory(participant, model, provider, options):
        from tribunal import llm as llm_module

        class Reporting(MockClient):
            def complete(self, system, user, temperature=None):
                content = super().complete(system, user, temperature)
                if reported is not None:
                    llm_module._notify_response(content, {"model": reported})
                return content

        return Reporting()

    return build_routed_client(
        assignment, client_factory=factory, identity_source=identity_source,
        enforce_model_identity=enforce, reviewer_model=reviewer_model,
    )


def test_missing_responding_model_never_reports_verified():
    client = _routed(reported=None, enforce=False)
    from tribunal.llm import invoke_client
    invoke_client(client, ("advocate", "jon"), "system", "user")
    report = client.identity_report()
    assert report["aggregate_status"] == "UNVERIFIED"
    assert report["aggregate_status"] != "VERIFIED"
    assert report["per_participant"]["jon"]["status"] == "UNVERIFIED"


def test_aggregate_identity_status_covers_verified_failed_and_not_applicable():
    from tribunal.llm import invoke_client

    verified = _routed(reported="vendor/expected")
    invoke_client(verified, ("advocate", "jon"), "system", "user")
    assert verified.identity_report()["aggregate_status"] == "VERIFIED"
    assert verified.identity_report()["per_participant"]["jon"]["status"] == "VERIFIED"

    failed = _routed(reported="vendor/surprise", enforce=False)
    invoke_client(failed, ("advocate", "jon"), "system", "user")
    assert failed.identity_report()["aggregate_status"] == "FAILED"

    synthetic = _routed(identity_source="local_label", enforce=False)
    invoke_client(synthetic, ("judge", "kant"), "system", "user")
    assert synthetic.identity_report()["aggregate_status"] == "NOT_APPLICABLE"


def test_equivalent_variant_responding_model_is_a_match_not_a_mismatch():
    client = _routed(reported="vendor/expected:free")
    from tribunal.llm import invoke_client
    invoke_client(client, ("advocate", "tyrion"), "system", "user")
    report = client.identity_report()
    assert report["mismatches"] == 0
    assert report["aggregate_status"] == "VERIFIED"
    assert report["per_participant"]["tyrion"]["status"] == "VERIFIED"


def test_distinct_requested_and_verified_participant_counts():
    from tribunal.llm import invoke_client

    single = _routed(reported="vendor/expected")
    for participant in PARTICIPANTS:
        invoke_client(single, ("advocate" if participant in ADVOCATES else "judge",
                               participant), "system", "user")
    report = single.identity_report()
    assert report["distinct_requested_participant_models"] == 1
    assert report["distinct_verified_participant_models"] == 1

    multi_models = {p: f"vendor/model-{i}" for i, p in enumerate(PARTICIPANTS)}
    multi = _routed(reported=None, enforce=False, reviewer_model="vendor/reviewer",
                    assignment=build_assignment("multi_llm", models=multi_models))
    for participant in PARTICIPANTS:
        invoke_client(multi, ("advocate" if participant in ADVOCATES else "judge",
                              participant), "system", "user")
    report = multi.identity_report()
    assert report["distinct_requested_participant_models"] == 7
    assert report["distinct_verified_participant_models"] == 0
    assert report["aggregate_status"] == "UNVERIFIED"


def test_per_call_and_per_participant_verification_is_recorded(tmp_path):
    calls = []
    assignment = build_assignment(
        "multi_llm", models={p: f"vendor/model-{i}" for i, p in enumerate(PARTICIPANTS)}
    )
    client = build_routed_client(assignment, client_factory=_confirming_factory(calls),
                                 reviewer_model="vendor/reviewer",
                                 identity_source="provider_reported")
    run_case(client, client, tmp_path / "run", seed=0)

    lines = [
        json.loads(line) for line in
        (tmp_path / "run" / "call_log.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert lines
    for line in lines:
        identity = line["model_identity"]
        assert identity["participant"] in set(PARTICIPANTS) | {"reviewer"}
        assert identity["requested_model"]
        assert identity["status"] == "match"
        assert line["responding_model"] == identity["responding_model"]

    report = client.identity_report()
    assert report["aggregate_status"] == "VERIFIED"
    assert set(report["per_participant"]) == set(PARTICIPANTS) | {"reviewer"}
    assert report["distinct_requested_participant_models"] == 7
    assert report["distinct_verified_participant_models"] == 7


# ---------------------------------------------------------------------------
# 6. Audit and provenance
# ---------------------------------------------------------------------------

def test_model_routing_records_assignment_identity_and_shared_quota(
        monkeypatch, tmp_path):
    install_http(monkeypatch)
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        results = run_case(client, client, tmp_path / "run", seed=0)

    routing = results["model_routing"]
    assert routing["execution_version"] == "multi_llm"
    assert routing["participant_models"] == FREE_MODELS
    assert routing["reviewer_model"] == REVIEWER_MODEL
    assert routing["identity_aggregate_status"] == "VERIFIED"
    assert routing["identity_checked"] == 14
    assert routing["identity_violations"] == []
    assert routing["distinct_requested_participant_models"] == 7
    assert routing["distinct_verified_participant_models"] == 7
    assert routing["shared_quota"]["scope"] == "one_shared_public_trial"
    assert routing["shared_quota"]["outbound_requests"] == 14
    assert routing["prompt_version"] == results["prompt_version"]

    metrics = json.loads((tmp_path / "run" / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["model_identity"]["aggregate_status"] == "VERIFIED"
    assert metrics["shared_quota"]["outbound_requests"] == 14
    assert metrics["tokens"]["available"] is True

    manifest = json.loads((tmp_path / "run" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["execution_routing"]["execution_version"] == "multi_llm"
    assert manifest["execution_routing"]["identity_aggregate_status"] == "VERIFIED"

    report = (tmp_path / "run" / "report.md").read_text(encoding="utf-8")
    assert "## Model routing" in report
    assert "Identity verification: `VERIFIED`" in report


def test_failed_public_run_preserves_partial_audit_without_results(
        monkeypatch, tmp_path):
    install_http(monkeypatch, status=429, headers={"Retry-After": "60"})
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        with pytest.raises(Exception):
            run_case(client, client, tmp_path / "run", seed=0)

    root = tmp_path / "run"
    assert not (root / "results.json").exists()
    assert not (root / "report.md").exists()
    for name in ("call_log.jsonl", "context.json", "metrics.json", "manifest.json"):
        assert (root / name).exists(), name
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "failed"
    assert manifest["error_category"]


def test_public_artifacts_never_contain_the_api_key(monkeypatch, tmp_path):
    install_http(monkeypatch)
    with public_free.public_trial(_multi(), confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        run_case(client, client, tmp_path / "run", seed=0)
    for path in sorted((tmp_path / "run").rglob("*")):
        if path.is_file():
            assert "fake-public-only" not in path.read_text(encoding="utf-8", errors="ignore"), path
    results = json.loads((tmp_path / "run" / "results.json").read_text(encoding="utf-8"))
    assert "fake-public-only" not in json.dumps(results)


# ---------------------------------------------------------------------------
# 7. Backend readiness (zero network calls)
# ---------------------------------------------------------------------------

def test_readiness_makes_zero_network_calls(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("readiness must not open a connection")

    monkeypatch.setattr(public_free, "HTTPSConnection", boom)
    for version in (None, *EXECUTION_VERSIONS):
        secrets = _multi() if version == "multi_llm" else _single()
        status, reason = public_free.readiness(secrets, confirmed=True, env={},
                                               version=version)
        assert status == "Ready", (version, reason)
    report = public_free.version_readiness(_single(), confirmed=True, env={})
    assert report["single_llm"]["ready"] is True


def test_readiness_reasons_are_specific_and_sanitized():
    status, reason = public_free.readiness(
        dict(BASE, OPENROUTER_API_KEY=""), confirmed=True, env={}, version="single_llm"
    )
    assert status == "Configuration required"
    assert "OpenRouter" in reason

    status, reason = public_free.readiness(
        dict(BASE, TRIBUNAL_PUBLIC_FREE_ENABLED="false"), confirmed=True, env={},
        version="single_llm",
    )
    assert status == "Configuration required"
    assert "disabled" in reason.lower()

    status, reason = public_free.readiness(_missing_multi("kant"), confirmed=True,
                                           env={}, version="multi_llm")
    assert status == "Configuration required"
    assert PARTICIPANT_KEYS["kant"] in reason

    duplicated = dict(_multi())
    duplicated[PARTICIPANT_KEYS["arendt"]] = FREE_MODELS["mill"]
    status, reason = public_free.readiness(duplicated, confirmed=True, env={},
                                           version="multi_llm")
    assert status == "Configuration required"
    assert "distinct" in reason

    status, reason = public_free.readiness(_single(TRIBUNAL_PUBLIC_FREE_MODEL="vendor/paid"),
                                           confirmed=True, env={}, version="single_llm")
    assert status == "Configuration required"

    status, reason = public_free.readiness(_single(), confirmed=False, env={},
                                           version="single_llm")
    assert status == "Confirmation required"


def test_readiness_never_claims_provider_availability_without_evidence():
    status, reason = public_free.readiness(_single(), confirmed=True, env={},
                                           version="single_llm")
    assert status == "Ready"
    lowered = reason.lower()
    assert "not verified" in lowered or "not guaranteed" in lowered
    assert "100%" not in lowered


def test_readiness_reports_quota_active_trial_cooldown_and_identity_states():
    secrets = _multi(**{"TRIBUNAL_PUBLIC_MAX_CALLS": "14"})
    with public_free.public_trial(secrets, confirmed=True, cooldown_until=0,
                                  env={}, version="multi_llm") as client:
        status, reason = public_free.readiness(secrets, confirmed=True, env={},
                                               version="multi_llm")
        assert status == "Trial already running"
        for _ in range(14):
            public_free.quota.reserve(client.participant_client("jon"))
        status, reason = public_free.readiness(secrets, confirmed=True, env={},
                                               version="multi_llm")
        assert status == "Quota exhausted"
    public_free.quota.requests.clear()

    status, reason = public_free.readiness(
        _single(), confirmed=True, env={}, version="single_llm",
        identity_report={"aggregate_status": "FAILED"},
    )
    assert status == "Temporarily unavailable"
    assert "match" in reason.lower()

    status, reason = public_free.readiness(
        _single(), confirmed=True, env={}, version="single_llm",
        identity_report={"aggregate_status": "UNVERIFIED"},
    )
    assert status == "Temporarily unavailable"
    assert "incomplete" in reason.lower()


def test_readiness_reports_provider_backoff_as_unavailable_model(monkeypatch):
    public_free.quota.backoff("120")
    status, reason = public_free.readiness(_single(), confirmed=True, env={},
                                           version="single_llm")
    assert status == "Temporarily unavailable"
    assert "unavailable" in reason.lower()


def test_identity_mismatch_is_detected_before_a_second_version_run():
    client = _routed(reported="vendor/surprise", enforce=True)
    from tribunal.llm import LLMError, invoke_client
    with pytest.raises(LLMError) as excinfo:
        invoke_client(client, ("advocate", "jon"), "system", "user")
    assert excinfo.value.category == "model_identity_mismatch"


# ---------------------------------------------------------------------------
# 10. Compatibility
# ---------------------------------------------------------------------------

def test_legacy_public_lane_configuration_and_client_are_unchanged():
    cfg = public_free.Settings.load(dict(BASE), env={})
    assert cfg.version is None
    assert cfg.models == {}
    assert cfg.reviewer_model is None
    assert cfg.model == "openrouter/free"
    assert public_free.Settings.load(dict(BASE), env={}).model == "openrouter/free"

    with public_free.public_trial(dict(BASE), confirmed=True, cooldown_until=0,
                                  env={}) as client:
        assert isinstance(client, public_free.PublicClient)
        assert client.model == "openrouter/free"
        assert client.model_selection == "free_router"
        assert client.quota_report()["scope"] == "one_shared_public_trial"


def test_existing_gemini_private_execution_configuration_still_resolves(monkeypatch):
    from tribunal.llm import LLMConfig, resolve_provider_name
    # The pytest environment may pre-set GEMINI_MODEL/TRIBUNAL_PROVIDER through
    # site initialisation; isolate this test so it exercises the supplied secrets.
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("TRIBUNAL_PROVIDER", raising=False)
    secrets = {
        "GEMINI_API_KEY": "fake-gemini-key-not-real",
        "GEMINI_MODEL": "example-gemini-model",
        **{k: v for k, v in MULTI.items()},
        SINGLE_KEY: SINGLE_MODEL,
        REVIEWER_KEY: REVIEWER_MODEL,
    }
    assert resolve_provider_name(None, secrets=secrets) == "gemini"
    cfg = LLMConfig.from_env(provider="gemini", secrets=secrets)
    assert cfg.model == "example-gemini-model"
    assert "fake-gemini-key-not-real" not in repr(cfg)
    # Public version configuration never changes the private provider selection.
    assert resolve_provider_name("gemini", secrets=secrets) == "gemini"
    with pytest.raises(Exception):
        resolve_provider_name("not-a-provider", secrets=secrets)


def test_synthetic_mock_execution_stays_compatible(tmp_path):
    from tribunal.llm import make_client
    client = make_client("mock")
    results = run_case(client, client, tmp_path / "plain", seed=0)
    assert "model_routing" not in results
    assert results["execution_mode"] == "mock"
    assert results["schema_version"] == 2
    assert results["reviewed"] is True


def test_plain_and_historical_runs_keep_their_shape(tmp_path):
    from tribunal.llm import make_client
    client = make_client("mock")
    results = run_case(client, client, tmp_path / "plain", seed=0)
    assert set(results["provider_config"]) == {"advocates", "judges"}
    assert "participant_models" not in results["provider_config"]["advocates"]
    assert "shared_quota" not in results
    from tribunal.report import render_case_report
    assert "## Model routing" not in render_case_report(results)
