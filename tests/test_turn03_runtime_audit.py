"""Turn 03 failing-first runtime auditability regression tests.

Written before the Turn 03 implementation so the red/green history is genuine.
All tests are offline: mock or scripted clients only, no network and no .env read.
"""
from __future__ import annotations

import io
import json
import threading
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from tribunal.facts import OPEN_QUESTIONS
from tribunal.profiles import JUDGES

from tribunal import facts, prompts
from tribunal.llm import LLMConfig, LLMError, MockClient, OpenAICompatClient
from tribunal.pipeline import PipelineError, call_with_validation, run_case
from tribunal.validate import validate_advocate


# ---------------------------------------------------------------------------
# Scripted offline clients
# ---------------------------------------------------------------------------

def advocate_json(position="The killing was a tragic last resort.", extra_point=None):
    points = [
        {"point": "The danger was concrete and based on facts.", "facts": ["F2", "F3"]},
        {"point": "No public process was available at that moment.", "facts": ["F6"]},
        {"point": "The alternative was a foreseeable massacre.", "facts": ["F4"]},
    ]
    if extra_point is not None:
        points[0]["point"] = extra_point
    return {
        "position": position,
        "argument": points,
        "strongest_against": {
            "statement": "Daenerys was unarmed and had no trial.",
            "answer": "That is true, but other options could not have stopped her.",
        },
        "doubt": "My guess, based on F5, is that she would have continued.",
        "closing": "I ask the judges to weigh the facts at the moment Jon acted.",
        "tone": "Plain, calm and concrete.",
        "admissions": [
            {"id": aid, "admission": "An honest profile concession.", "facts": [], "basis": "role_profile_instruction"}
            for aid in ("unarmed", "deceived_trust", "no_public_process", "tyrion_influence", "possible_turmoil")
        ],
        "open_questions": [
            {"name": name, "response": "A limited assessment.", "facts": ["F2"]}
            for name in OPEN_QUESTIONS
        ],
    }


def judge_json(verdict="JUSTIFIED"):
    return {
        "verdict": verdict,
        "main_principle": "Respect persons and the rule of law.",
        "reasons": [
            {"reason": "The threat was immediate and supported by the record.", "facts": ["F2"]},
            {"reason": "No public authority remained to restrain her.", "facts": ["F6"]},
        ],
        "strongest_objection": {
            "objection": "Daenerys was unarmed.",
            "answer": "The killing was still aimed at preventing further mass killing.",
        },
        "doubt": "A different reading of F5 would flip this ruling.",
    }


class RecordingClient:
    model = "recording"

    def __init__(self):
        self.calls = []
        self.lock = threading.Lock()

    def complete(self, system, user, temperature=None):
        with self.lock:
            self.calls.append({"system": system, "user": user, "temperature": temperature})
        if "Review a single draft" in system:
            return json.dumps({"evidence": [], "role": [], "required_output": []})
        if '"verdict":' in system:
            draft = judge_json()
            key = "kant" if "Judge A" in system else ("mill" if "Judge B" in system else "arendt")
            draft["questions"] = [{"question": q, "answer": "Applied with uncertainty.", "facts": ["F2"]}
                                  for q in JUDGES[key]["questions"]]
            draft["limits_application"] = "This fictional application has explicit limits."
            return json.dumps(draft)
        draft = advocate_json()
        if "Tyrion Lannister" in system:
            ids = ["raised_daenerys", "betrayed_varys", "misjudged", "needs_atonement", "prediction_not_proof", "uncertainty"]
        elif "Daenerys Targaryen" in system:
            ids = ["attack_after_surrender", "civilians_killed", "speech_more_wars", "fear_was_reasonable", "power_dangerous"]
        elif "Grey Worm" in system:
            ids = ["daenerys_atrocities", "executed_surrendered_prisoners", "bias_grief_loyalty", "institutions_collapsed"]
        else:
            ids = ["unarmed", "deceived_trust", "no_public_process", "tyrion_influence", "possible_turmoil"]
        draft["admissions"] = [{"id": aid, "admission": "An honest profile concession.", "facts": [], "basis": "role_profile_instruction"} for aid in ids]
        return json.dumps(draft)


class RetryJonClient(MockClient):
    model = "retry-jon"

    def __init__(self):
        self.jon_calls = 0
        self.lock = threading.Lock()

    def complete(self, system, user, temperature=None):
        if "You are Jon Snow" in system:
            with self.lock:
                self.jon_calls += 1
                call_no = self.jon_calls
            if call_no == 1:
                return json.dumps({"position": "incomplete"})
        return super().complete(system, user, temperature)


class FailingJonClient(MockClient):
    model = "failing-jon"

    def __init__(self, message=None):
        self.message = message or (
            "upstream failure Authorization: Bearer sk-synth-bearer-secret "
            "api_key=sk-synth-secret-123456"
        )

    def complete(self, system, user, temperature=None):
        if "You are Jon Snow" in system:
            raise LLMError(self.message, category="provider_http_error")
        return super().complete(system, user, temperature)


class EchoSecretClient(MockClient):
    model = "echo-secret"

    def complete(self, system, user, temperature=None):
        if "You are Jon Snow" in system:
            out = advocate_json(
                extra_point="My guess uses sk-synth-secret-123456 and Bearer synth-bearer-token."
            )
            return json.dumps(out)
        return super().complete(system, user, temperature)


class AlwaysInvalidJudge(MockClient):
    model = "always-invalid-judge"

    def complete(self, system, user, temperature=None):
        if "Judge B" in system:
            return json.dumps({"verdict": "MAYBE"})
        return super().complete(system, user, temperature)


class ClaimsClient(MockClient):
    """Jon cites an unlabeled prediction plus a labeled guess; others use mock."""

    model = "claims"

    def complete(self, system, user, temperature=None):
        if "You are Jon Snow" in system:
            return json.dumps(advocate_json(
                extra_point="Daenerys would certainly kill everyone after the surrender.",
            ))
        if "Review a single draft" in system:
            return json.dumps({"evidence": [], "role": [], "required_output": []})
        return super().complete(system, user, temperature)


# ---------------------------------------------------------------------------
# Complete audit bundle and context capture
# ---------------------------------------------------------------------------

def test_mock_run_writes_complete_audit_bundle(tmp_path):
    from tribunal.audit import verify_manifest

    res = run_case(MockClient(), MockClient(), tmp_path, seed=1, shuffle=True)
    for name in ("results.json", "report.md", "call_log.jsonl", "context.json",
                 "manifest.json", "metrics.json", "isolation_report.json",
                 "evidence_trace.json"):
        assert (tmp_path / name).exists(), name
    assert len(list((tmp_path / "advocates").glob("*.json"))) == 4
    assert len(list((tmp_path / "judges").glob("*.json"))) == 3
    assert res["trial_id"] and (tmp_path / "manifest.json").exists()

    context = json.loads((tmp_path / "context.json").read_text(encoding="utf-8"))
    assert context["trial_id"] == res["trial_id"]
    assert len(context["calls"]) == 14
    assert all(c["trial_id"] == res["trial_id"] for c in context["calls"])
    assert len({c["call_id"] for c in context["calls"]}) == 14

    lines = [json.loads(x) for x in
             (tmp_path / "call_log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 14
    assert {x["stage"] for x in lines} == {"advocate", "judge", "pack_review"}
    for rec in lines:
        for key in ("call_id", "trial_id", "agent", "stage", "attempt", "started_at",
                    "ended_at", "duration_ms", "model", "provider", "execution_mode",
                    "status", "validation_outcome", "review_outcome", "error_category",
                    "usage_available", "input_tokens", "output_tokens", "total_tokens"):
            assert key in rec, (key, rec)
        assert rec["status"] == "success"
        assert rec["duration_ms"] >= 0
        assert rec["usage_available"] is False
        assert rec["input_tokens"] is None and rec["output_tokens"] is None
        assert rec["total_tokens"] is None
    assert all(x["execution_mode"] == "mock" for x in lines)

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert "manifest.json" not in manifest["artifact_checksums"]
    assert manifest["trial_id"] == res["trial_id"]
    assert manifest["case_id"] == "TRB-JS-001"
    assert manifest["status"] == "completed"
    for key in ("execution_mode", "timestamp", "app_version", "schema_version",
                "git", "charge_sheet_sha256", "profile_hashes", "prompt_hashes",
                "model_config", "seed", "advocate_order_shown_to_judges",
                "reviewed", "artifact_checksums"):
        assert key in manifest, key
    check = verify_manifest(tmp_path)
    assert check["ok"] is True
    assert check["checked"] == len(manifest["artifact_checksums"])

    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["total_duration_ms"] >= 0
    assert metrics["counts"]["total_calls"] == 14
    assert metrics["counts"]["generation_calls"] == 7
    assert metrics["counts"]["review_calls"] == 7
    assert metrics["counts"]["failed_calls"] == 0
    assert metrics["tokens"]["available"] is False
    assert metrics["cost"]["available"] is False
    assert metrics["isolation"]["overall"] == "PASS"

    iso = json.loads((tmp_path / "isolation_report.json").read_text(encoding="utf-8"))
    assert iso["overall_status"] == "PASS"
    assert len(iso["checks"]) == 9
    assert all(c["status"] == "PASS" for c in iso["checks"])
    assert "does not prove" in iso["limitations"].lower()

    trace = json.loads((tmp_path / "evidence_trace.json").read_text(encoding="utf-8"))
    assert set(trace["facts"]) == {f"F{i}" for i in range(1, 9)}
    assert trace["trial_id"] == res["trial_id"]


def test_context_capture_matches_actual_sanitized_inputs_and_hashes(tmp_path):
    from tribunal.audit import canonical_json, sha256_text

    rec = RecordingClient()
    res = run_case(rec, rec, tmp_path, seed=2, shuffle=True)
    context = json.loads((tmp_path / "context.json").read_text(encoding="utf-8"))
    captured_pairs = sorted((c["system_message"], c["user_message"]) for c in context["calls"])
    actual_pairs = sorted((c["system"], c["user"]) for c in rec.calls)
    assert captured_pairs == actual_pairs
    for entry in context["calls"]:
        assert entry["model"] == "recording"
        assert entry["provider"]
        assert entry["prompt_version"] == prompts.PROMPT_VERSION
        assert entry["generation_settings"]
        assert entry["timestamp"]
        assert entry["stage"] in {"advocate", "judge", "pack_review"}
        assert entry["agent"] in {"jon", "tyrion", "daenerys", "grey_worm",
                                  "kant", "mill", "arendt"}
        assert entry["trial_id"] == res["trial_id"]
        assert entry["call_id"].startswith("call")
        assert entry["system_sha256"] == sha256_text(entry["system_message"])
        assert entry["user_sha256"] == sha256_text(entry["user_message"])
        expected = sha256_text(canonical_json(
            {"system": entry["system_message"], "user": entry["user_message"]}))
        assert entry["prompt_hash"] == expected
        assert entry["input_hash"] == expected
        assert entry["additional_visible_context"] == {}
        # Deterministic serialization, no hidden routing markers.
        assert "[ROLE:" not in canonical_json(entry)


def test_live_context_request_hash_usage_and_redaction(tmp_path, monkeypatch):
    from tribunal.audit import TrialAudit, sha256_json

    captured = []

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(self.payload).encode()

    def fake_urlopen(req, timeout=None):
        payload = json.loads(req.data.decode())
        captured.append(payload)
        return FakeResponse({
            "choices": [{"message": {"content": json.dumps(advocate_json()),
                                     "reasoning_content": "PRIVATE_CHAIN_OF_THOUGHT"}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
        })

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    secret_key = "sk-live-synthetic-secret-987654"
    client = OpenAICompatClient(LLMConfig(
        base_url="https://example.test/v1", api_key=secret_key, model="live-model",
        temperature=0.2, max_tokens=321, reasoning_effort="low",
    ))
    audit = TrialAudit(tmp_path)
    result = call_with_validation(
        client, "system visible prompt", "user visible prompt",
        validate_advocate, max_retries=0, temperature=0.3,
        stage="advocate", agent="jon", trial="legacy-label",
        audit=audit, prompt_variant="advocate", visible_context={"note": "ok"},
    )
    assert result["ok"] is True
    context = json.loads((tmp_path / "context.json").read_text(encoding="utf-8"))
    assert len(context["calls"]) == 1
    entry = context["calls"][0]
    assert entry["system_message"] == "system visible prompt"
    assert entry["user_message"] == "user visible prompt"
    assert entry["additional_visible_context"] == {"note": "ok"}
    assert entry["model"] == "live-model"
    assert entry["execution_mode"] == "live"
    assert entry["generation_settings"]["temperature"] == 0.3
    assert entry["generation_settings"]["max_tokens"] == 321
    assert entry["generation_settings"]["reasoning_effort"] == "low"
    assert entry["provider_request_sha256"] == sha256_json(captured[0])
    assert entry["provider_request_verification"] == "matched"

    lines = [json.loads(x) for x in
             (tmp_path / "call_log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 1
    rec = lines[0]
    assert rec["status"] == "success"
    assert rec["usage_available"] is True
    assert (rec["input_tokens"], rec["output_tokens"], rec["total_tokens"]) == (11, 7, 18)
    assert rec["input_tokens"] == 11 and rec["output_text"]
    blob = "".join(p.read_text(encoding="utf-8") for p in tmp_path.rglob("*") if p.is_file())
    assert secret_key not in blob
    assert "PRIVATE_CHAIN_OF_THOUGHT" not in blob


# ---------------------------------------------------------------------------
# Call lifecycle logging, partial failures and retries
# ---------------------------------------------------------------------------

def test_call_log_records_generation_review_and_repair(tmp_path):
    run_case(RetryJonClient(), MockClient(), tmp_path, max_retries=1)
    lines = [json.loads(x) for x in
             (tmp_path / "call_log.jsonl").read_text(encoding="utf-8").splitlines()]
    jon = [r for r in lines if r["agent"] == "jon" and r["stage"] == "advocate"]
    assert [r["attempt"] for r in jon] == [1, 2]
    assert jon[0]["validation_outcome"] == "validation_failed"
    assert jon[0]["retry_status"] == "retry_scheduled"
    assert jon[0]["attempt_kind"] == "generation"
    assert jon[1]["validation_outcome"] == "validated"
    assert jon[1]["retry_status"] == "accepted"
    assert jon[1]["attempt_kind"] == "repair"
    assert jon[1]["review_outcome"] == "passed"
    reviews = [r for r in lines if r["stage"] == "pack_review" and r["agent"] == "jon"]
    assert len(reviews) == 1
    assert reviews[0]["parent_call_id"] == jon[1]["call_id"]
    assert jon[1]["call_id"] in jon[1].get("review_call_ids", [reviews[0]["call_id"]])


def test_failed_provider_call_persists_audit_artifacts_without_completed_reports(tmp_path):
    from tribunal.audit import verify_manifest

    with pytest.raises(PipelineError):
        run_case(FailingJonClient(), MockClient(), tmp_path, max_retries=1)
    assert not (tmp_path / "results.json").exists()
    assert not (tmp_path / "report.md").exists()
    for name in ("call_log.jsonl", "context.json", "manifest.json", "metrics.json",
                 "isolation_report.json", "evidence_trace.json"):
        assert (tmp_path / name).exists(), name
    assert len(list((tmp_path / "advocates").glob("*.json"))) == 4
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "failed"
    assert verify_manifest(tmp_path)["ok"] is True
    lines = [json.loads(x) for x in
             (tmp_path / "call_log.jsonl").read_text(encoding="utf-8").splitlines()]
    jon = [r for r in lines if r["agent"] == "jon"]
    assert len(jon) == 2
    assert all(r["status"] == "provider_error" for r in jon)
    assert all(r["error_category"] == "provider_http_error" for r in jon)
    assert [r["retry_status"] for r in jon] == ["retry_scheduled", "exhausted"]
    context = json.loads((tmp_path / "context.json").read_text(encoding="utf-8"))
    assert len([c for c in context["calls"] if c["agent"] == "jon"]) == 2
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["counts"]["failed_calls"] >= 2
    blob = "".join(p.read_text(encoding="utf-8")
                   for p in tmp_path.rglob("*") if p.is_file())
    assert "sk-synth-bearer-secret" not in blob
    assert "sk-synth-secret-123456" not in blob


def test_validation_retry_exhaustion_logged_without_success_reports(tmp_path):
    with pytest.raises(PipelineError):
        run_case(MockClient(), AlwaysInvalidJudge(), tmp_path, max_retries=1)
    assert not (tmp_path / "results.json").exists()
    assert not (tmp_path / "report.md").exists()
    lines = [json.loads(x) for x in
             (tmp_path / "call_log.jsonl").read_text(encoding="utf-8").splitlines()]
    mill = [r for r in lines if r["agent"] == "mill" and r["stage"] == "judge"]
    assert len(mill) == 2
    assert all(r["validation_outcome"] == "validation_failed" for r in mill)
    assert mill[0]["retry_status"] == "retry_scheduled"
    assert mill[1]["retry_status"] == "exhausted"
    assert mill[1]["error_category"] is None
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["counts"]["validation_failures"] >= 2


def test_synthetic_credentials_never_persisted_in_any_artifact(tmp_path):
    run_case(EchoSecretClient(), MockClient(), tmp_path)
    blob = "".join(p.read_text(encoding="utf-8")
                   for p in tmp_path.rglob("*") if p.is_file())
    assert "sk-synth-secret-123456" not in blob
    assert "synth-bearer-token" not in blob
    context = json.loads((tmp_path / "context.json").read_text(encoding="utf-8"))
    assert context["redaction"]["enabled"] is True
    for entry in context["calls"]:
        assert "sk-synth-secret-123456" not in entry["system_message"]
        assert "sk-synth-secret-123456" not in entry["user_message"]


def test_concurrent_runs_have_unique_trial_ids_and_independent_artifacts(tmp_path):
    dirs = [tmp_path / f"run-{i}" for i in range(3)]

    def work(d):
        return run_case(MockClient(), MockClient(), d, seed=3, shuffle=True)

    with ThreadPoolExecutor(max_workers=3) as ex:
        results = list(ex.map(work, dirs))
    trial_ids = [r["trial_id"] for r in results]
    assert len(set(trial_ids)) == 3
    all_call_ids = []
    for d, tid in zip(dirs, trial_ids):
        context = json.loads((d / "context.json").read_text(encoding="utf-8"))
        calls = [json.loads(x) for x in
                 (d / "call_log.jsonl").read_text(encoding="utf-8").splitlines()]
        assert context["trial_id"] == tid
        assert {c["trial_id"] for c in context["calls"]} == {tid}
        assert {c["trial_id"] for c in calls} == {tid}
        all_call_ids.extend(c["call_id"] for c in context["calls"])
        assert len({c["call_id"] for c in context["calls"]}) == len(context["calls"])
        for other in set(trial_ids) - {tid}:
            for p in d.rglob("*"):
                if p.is_file():
                    assert other not in p.read_text(encoding="utf-8"), (p, other)
    assert len(set(all_call_ids)) == len(all_call_ids) == 42


# ---------------------------------------------------------------------------
# Metrics, cost, manifest integrity and archive export
# ---------------------------------------------------------------------------

def test_compute_metrics_separates_timings_and_optional_pricing():
    from tribunal.audit import compute_metrics

    calls = [
        {"call_id": "c1", "trial_id": "t1", "agent": "jon", "stage": "advocate",
         "attempt": 1, "duration_ms": 400.0, "status": "success",
         "validation_outcome": "validated", "review_outcome": "passed",
         "retry_status": "accepted", "error_category": None, "attempt_kind": "generation",
         "usage_available": True, "input_tokens": 1000, "output_tokens": 500,
         "total_tokens": 1500, "provider": "openai", "model": "m"},
        {"call_id": "c2", "trial_id": "t1", "agent": "jon", "stage": "pack_review",
         "attempt": 1, "duration_ms": 100.0, "status": "success",
         "validation_outcome": "validated", "review_outcome": "passed",
         "retry_status": "accepted", "error_category": None, "attempt_kind": "review",
         "usage_available": False, "input_tokens": None, "output_tokens": None,
         "total_tokens": None, "provider": "openai", "model": "m"},
    ]
    iso = {"overall_status": "PASS", "checks": []}
    trace = {"facts": {"F1": {"citation_frequency": 2}, "F2": {"citation_frequency": 0}},
             "summary": {"total_citations": 2}}
    m = compute_metrics(call_records=calls, isolation_report=iso, evidence_trace=trace,
                        total_duration_ms=1000.0, trial_id="t1")
    assert m["total_duration_ms"] == 1000.0
    assert m["provider_calls_duration_ms"] == 500.0
    assert m["application_overhead_ms"] == 500.0
    assert m["counts"]["total_calls"] == 2
    assert m["counts"]["generation_calls"] == 1
    assert m["per_agent"]["jon"]["duration_ms"] == 500.0
    assert m["tokens"]["input_tokens"] == 1000
    assert m["tokens"]["output_tokens"] == 500
    assert m["tokens"]["total_tokens"] == 1500
    assert m["tokens"]["available"] is True
    assert m["tokens"]["calls_with_usage"] == 1
    assert m["tokens"]["calls_without_usage"] == 1
    assert m["cost"]["available"] is False
    assert m["citations"]["total"] == 2
    assert m["isolation"]["overall"] == "PASS"

    priced = compute_metrics(call_records=calls, isolation_report=iso,
                             evidence_trace=trace, total_duration_ms=1000.0,
                             trial_id="t1", pricing={
                                 "input_per_million": 2.0,
                                 "output_per_million": 4.0,
                                 "currency": "USD",
                             })
    assert priced["cost"]["available"] is True
    assert priced["cost"]["currency"] == "USD"
    assert priced["cost"]["amount"] == pytest.approx(0.004)
    assert priced["cost"]["complete"] is False

    no_pricing = compute_metrics(call_records=calls, isolation_report=iso,
                                 evidence_trace=trace, total_duration_ms=1000.0,
                                 trial_id="t1", pricing=None)
    assert no_pricing["cost"]["available"] is False


def test_manifest_integrity_detects_modified_and_missing_artifacts(tmp_path):
    from tribunal.audit import verify_manifest

    run_case(MockClient(), MockClient(), tmp_path)
    assert verify_manifest(tmp_path)["ok"] is True
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert "manifest.json" not in manifest["artifact_checksums"]

    original = (tmp_path / "metrics.json").read_text(encoding="utf-8")
    (tmp_path / "metrics.json").write_text(original + "\n", encoding="utf-8")
    bad = verify_manifest(tmp_path)
    assert bad["ok"] is False
    assert "metrics.json" in bad["modified"]
    (tmp_path / "metrics.json").write_text(original, encoding="utf-8")
    assert verify_manifest(tmp_path)["ok"] is True

    (tmp_path / "advocates" / "jon.json").unlink()
    missing = verify_manifest(tmp_path)
    assert missing["ok"] is False
    assert "advocates/jon.json" in missing["missing"]

    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "results.json").write_text(json.dumps({"case_id": "TRB-JS-001"}),
                                         encoding="utf-8")
    out = verify_manifest(legacy)
    assert out["ok"] is False and out["manifest_found"] is False


def test_audit_bundle_zip_is_safe_and_supports_failures(tmp_path):
    from tribunal.audit import (
        build_audit_bundle, export_audit_bundle, verify_manifest,
    )

    run_dir = tmp_path / "completed"
    run_case(MockClient(), MockClient(), run_dir)
    # Unrelated files and symlinks must never enter the archive.
    (run_dir / "unrelated_secret.txt").write_text("should-not-be-bundled", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("outside-secret", encoding="utf-8")
    (run_dir / "outside_link.txt").symlink_to(outside)
    data = build_audit_bundle(run_dir)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        assert "manifest.json" in names
        assert "results.json" in names and "report.md" in names
        assert "call_log.jsonl" in names and "context.json" in names
        assert "advocates/jon.json" in names and "judges/kant.json" in names
        assert not any(n.startswith("/") or ".." in n.split("/") for n in names)
        assert "unrelated_secret.txt" not in names
        assert "outside_link.txt" not in names
        assert not any("should-not-be-bundled" in zf.read(n).decode("utf-8", "ignore")
                       for n in names)
    out = export_audit_bundle(run_dir, tmp_path / "exports" / "bundle.zip")
    assert out.exists() and zipfile.is_zipfile(out)
    assert "completed" in out.name or out.name.endswith(".zip")

    failed = tmp_path / "failed"
    with pytest.raises(PipelineError):
        run_case(FailingJonClient(), MockClient(), failed, max_retries=0)
    failed_data = build_audit_bundle(failed)
    with zipfile.ZipFile(io.BytesIO(failed_data)) as zf:
        names = set(zf.namelist())
        assert "manifest.json" in names and "call_log.jsonl" in names
        assert "results.json" not in names and "report.md" not in names
        assert "advocates/jon.json" in names
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["status"] == "failed"
        extract = tmp_path / "extracted_failed"
        zf.extractall(extract)
    assert verify_manifest(extract)["ok"] is True


# ---------------------------------------------------------------------------
# Progress events and human calibration foundation
# ---------------------------------------------------------------------------

def test_progress_events_reflect_real_state_and_sanitize(tmp_path):
    events = []
    res = run_case(MockClient(), MockClient(), tmp_path / "ok", seed=1,
                   on_event=events.append)
    names = [e["event"] for e in events]
    assert names[0] == "trial_started" and names[-1] == "trial_completed"
    required = {"trial_started", "agent_started", "generation_completed",
                "validation_completed", "review_started", "review_completed",
                "agent_completed", "judge_stage_started", "trial_completed"}
    assert required <= set(names)
    assert all(e["trial_id"] == res["trial_id"] for e in events)
    assert all(e["timestamp"] for e in events)
    first_adv_start = names.index("agent_started")
    first_gen = names.index("generation_completed")
    first_val = names.index("validation_completed")
    first_rev_start = names.index("review_started")
    first_rev_end = names.index("review_completed")
    first_adv_end = names.index("agent_completed")
    assert first_adv_start < first_gen < first_val < first_rev_start < first_rev_end < first_adv_end
    judge_start = names.index("judge_stage_started")
    adv_ends = [i for i, e in enumerate(events)
                if e["event"] == "agent_completed" and e["stage"] == "advocate"]
    assert len(adv_ends) == 4 and max(adv_ends) < judge_start
    # judge_stage_started must be emitted before any judge agent starts.
    assert all(i > judge_start for i in range(len(events))
               if events[i]["event"] == "agent_started" and events[i]["stage"] == "judge")

    retry_events = []
    run_case(RetryJonClient(), MockClient(), tmp_path / "retry", max_retries=1,
             on_event=retry_events.append)
    retry_names = [e["event"] for e in retry_events]
    assert "retry_started" in retry_names
    assert any(e["event"] == "retry_started" and e.get("attempt") == 2
               for e in retry_events)

    fail_events = []
    with pytest.raises(PipelineError):
        run_case(FailingJonClient(), MockClient(), tmp_path / "fail", max_retries=0,
                 on_event=fail_events.append)
    assert fail_events[-1]["event"] == "trial_failed"
    blob = json.dumps(fail_events)
    assert "sk-synth-bearer-secret" not in blob and "sk-synth-secret-123456" not in blob


def test_calibration_templates_leave_human_fields_empty_and_compare_when_filled(tmp_path):
    from tribunal.audit import build_evidence_trace
    from tribunal.calibration import (
        build_claim_support_template, build_persona_calibration_template,
        compute_calibration_metrics, record_human_review,
        write_calibration_template,
    )
    from tribunal.evals import persona_fidelity

    run_case(MockClient(), MockClient(), tmp_path / "run")
    trace = json.loads((tmp_path / "run" / "evidence_trace.json").read_text(encoding="utf-8"))
    claim_tpl = build_claim_support_template(trace)
    assert claim_tpl["kind"] == "claim_support"
    assert claim_tpl["items"]
    metrics = compute_calibration_metrics(claim_tpl)
    assert metrics["available"] is False
    assert metrics["labeled_items"] == 0
    assert metrics["agreement_rate"] is None
    for item in claim_tpl["items"]:
        for key in ("item_id", "claim", "evidence_refs", "model_evaluation",
                    "human_label", "human_rationale", "reviewer_id",
                    "adjudication_status"):
            assert key in item
        assert item["human_label"] is None
        assert item["human_rationale"] is None
        assert item["reviewer_id"] is None
        assert item["adjudication_status"] == "pending_human_review"
    first = claim_tpl["items"][0]
    predicted = first["model_evaluation"]["label"]
    record_human_review(claim_tpl, first["item_id"], human_label=predicted,
                        human_rationale="Checked against F2/F3.", reviewer_id="R1",
                        adjudication_status="adjudicated")
    m1 = compute_calibration_metrics(claim_tpl)
    assert m1["available"] is True and m1["labeled_items"] == 1
    assert m1["agreement_rate"] == 1.0
    second = claim_tpl["items"][1]
    record_human_review(claim_tpl, second["item_id"],
                        human_label=str(second["model_evaluation"]["label"]) + "-different",
                        human_rationale="Disagree with deterministic label.",
                        reviewer_id="R2", adjudication_status="adjudicated")
    m2 = compute_calibration_metrics(claim_tpl)
    assert m2["labeled_items"] == 2 and m2["agreement_rate"] == 0.5

    persona = persona_fidelity(MockClient(), [tmp_path / "run"], tmp_path / "evals")
    persona_tpl = build_persona_calibration_template(persona)
    assert persona_tpl["kind"] == "persona_fidelity"
    assert persona_tpl["items"]
    assert all(i["human_label"] is None and i["reviewer_id"] is None
               for i in persona_tpl["items"])
    assert compute_calibration_metrics(persona_tpl)["available"] is False

    written = write_calibration_template(claim_tpl, tmp_path / "calibration")
    assert Path(written).exists()
    assert (tmp_path / "calibration" / "claim_support_calibration.md").exists()


# ---------------------------------------------------------------------------
# Legacy compatibility and Streamlit bundle preservation
# ---------------------------------------------------------------------------

def test_legacy_artifact_without_audit_metadata_is_not_silently_reinterpreted():
    from tribunal.report import render_case_report
    legacy = {
        "case_id": "TRB-JS-001", "advocate_model": "old", "judge_model": "old",
        "advocate_order_shown_to_judges": ["jon", "tyrion", "daenerys", "grey_worm"],
        "seconds": 1.0,
        "advocates": {k: {"name": k, "side": "x", "ok": False, "output": None,
                          "attempts": []} for k in
                      ("jon", "tyrion", "daenerys", "grey_worm")},
        "judges": {k: {"name": k, "based_on": "x", "ok": False, "output": None,
                       "attempts": []} for k in ("kant", "mill", "arendt")},
    }
    md = render_case_report(legacy)
    assert "legacy" not in md.lower() or "No valid" in md
    assert "trial_id" not in md


def test_streamlit_execute_preserves_audit_bundle_in_session_state(monkeypatch):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    import tribunal.llm as llm

    monkeypatch.setattr(llm, "make_client", lambda provider, **kw: MockClient())
    app = Path(__file__).resolve().parents[1] / "streamlit_app.py"
    at = AppTest.from_file(str(app), default_timeout=30)
    at.run()
    assert not at.exception
    at.button(key="dossier_run_mock").click().run()
    assert not at.exception
    state = at.session_state
    assert state["result"] is not None
    data = state["audit_bundle"]
    assert isinstance(data, (bytes, bytearray)) and len(data) > 0
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        assert "manifest.json" in names and "results.json" in names
        assert "call_log.jsonl" in names and "context.json" in names
        assert not any(n.startswith("/") or ".." in n.split("/") for n in names)
