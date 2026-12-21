# Turn 03 verification — Runtime auditability

[Development log](../development/turn-03.md) · [Runtime audit reference](../runtime-audit.md) · [Requirements traceability](../requirements-traceability.md)

Verification date: 2026-12-22. Repository base at verification start: commit `afb91b3`
(`docs: define runtime auditability and context isolation acceptance criteria`), with Turn 03
changes uncommitted. Python 3.14.6; runtime standard library only; pytest/Streamlit available
locally. No `.env` contents, API keys, authorization headers or provider response bodies were
read into implementation artifacts, logged or committed.

## 1. Failing-first evidence (pre-implementation)

New regression modules were added before implementation:

- `tests/test_turn03_isolation_evidence.py` (6 test functions) failed at collection:
  `ModuleNotFoundError: No module named 'tribunal.audit'` (`/tmp/turn03_red.log`).
- `tests/test_turn03_runtime_audit.py` (15 test functions) failed on missing `tribunal.audit`
  and missing Streamlit `audit_bundle` state: `14 failed, 1 passed in 1.48s`
  (`/tmp/turn03_red_runtime.log`).

Corrections made to three newly written failing-first expectations after implementation revealed
fixture/ordering mistakes (requirements preserved, not weakened):

1. Progress check direction corrected to assert `judge_stage_started` occurs before judge
   `agent_started` events.
2. Evidence trace fixture expectation corrected to the actual deterministic mock judge facts
   `["F2", "F6"]` for the first reason.
3. Generation call-log `review_call_ids` expectation clarified to include the parent generation
   call ID and linked review call IDs.

## 2. Final offline suite (green)

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
```

Observed result after implementation and documentation updates (final rerun is recorded in the
task completion report): `65 passed in 12.03s` (44 baseline tests + 21 Turn 03 tests). Test
coverage includes mock complete audit bundles, actual sanitized context capture, live request hash
and usage metadata with synthetic credentials, incremental generation/review/repair logging,
failed provider calls and retry exhaustion with partial persistence, synthetic credential
redaction, concurrent unique trial IDs, deliberate contamination detection for ISO-01–ISO-09,
evidence reverse lookup and label distinctions, metrics timing/cost separation, manifest
integrity/modified/missing artifacts, safe ZIP export for completed/failed runs, progress events,
calibration templates/metrics, legacy compatibility and Streamlit AppTest with session-state
audit bundle preservation.

## 3. Offline mock CLI, experiment and batch verification

All commands below ran in a fresh temporary directory with `--provider mock`:

```sh
TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/runs"
RUN=$(ls -d "$TMP"/runs/2* | sort | head -n 1)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal stability --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal order --provider mock --run "$RUN" -n 2 --seed 0
PYTHONDONTWRITEBYTECODE=1 python -m tribunal ablation --provider mock --run "$RUN" -n 2
PYTHONDONTWRITEBYTECODE=1 python -m tribunal persona --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
PYTHONDONTWRITEBYTECODE=1 python -m tribunal facts --provider mock --runs "$TMP"/runs/2* --out "$TMP/evals"
OUT="$TMP/batch" N_RUNS=2 REPS=2 ABL=2 EXTRA="--provider mock" \
  PYTHONDONTWRITEBYTECODE=1 bash scripts/run_all.sh
```

Observed: exit code 0 for the complete sequence and batch; the case run directory contained
`results.json`, `report.md`, `call_log.jsonl`, `context.json`, `manifest.json`, `metrics.json`,
`isolation_report.json`, `evidence_trace.json`, `advocates/` and `judges/`. Persona and fact
evaluation reports retained the same-model grader warning and human-review limitation text.
No mock numbers are interpreted as substantive model evidence.

## 4. Historical artifact integrity

SHA-256 snapshots taken before Turn 03 edits:

```sh
sha256sum -c /tmp/turn03_runs_full_before.sha256
sha256sum -c /tmp/tribunal_runs_before.sha256
```

Observed exit code 0 for both; all 137 historical files under `runs/` (and legacy snapshot)
remained unchanged and were not rewritten.

## 5. Streamlit verification

`tests/test_turn03_runtime_audit.py::test_streamlit_execute_preserves_audit_bundle_in_session_state`
uses `streamlit.testing.v1.AppTest` with `tribunal.llm.make_client` monkeypatched to
`MockClient`. Observed: no app exception; clicking the primary button produced a result and
non-empty `st.session_state["audit_bundle"]` bytes containing `manifest.json`, `results.json`,
`call_log.jsonl` and `context.json` with no absolute/traversal archive paths. No UI redesign or
live call was involved in this test.

## 6. Isolation verification outcomes

Offline mock run: `isolation_report.json` overall `PASS`, all nine checks `PASS`, with non-empty
`call_ids`, explicit evidence and limitations stating the checks do not prove internal
independence. Negative tests deliberately tampered captured contexts (charge sheet, profile
swap, injected other output, changed judge input, wrong judge prompt, injected other ruling,
extra reviewer field, reused trial ID, identity-bearing bare prompt) and observed `FAIL` for the
corresponding check. Failed provider runs report `FAIL`/`UNVERIFIED` rather than `PASS`.

## 7. Verification limitations and incident disclosure

- Live provider behavior, model compliance, semantic support, semantic review accuracy and
  human calibration agreement remain unverified offline. No human calibration labels exist.
- **Accidental live invocation during smoke checking:** one batch smoke command accidentally
  omitted `EXTRA="--provider mock"`. It therefore used the local provider configuration and
  produced temporary outputs in a temporary directory outside the project before it was
  terminated. Those temporary outputs were deleted and were **not** used as verification
  evidence; no credentials were printed or persisted in project artifacts. All reported mock
  smoke results above come from the subsequent explicitly mock-only invocation. This incident
  is a deviation from the intended offline-only verification protocol and is recorded here for
  audit transparency.
- Historical runs lack the Turn 03 artifacts; `verify_manifest` reports `ok: false,
  manifest_found: false` and does not silently reinterpret them.
- Checksums prove artifact integrity, not reproducible live generation or semantic truth.
