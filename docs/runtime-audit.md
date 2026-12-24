# Runtime auditability and traceability

[Specification](../SPECIFICATION.md) · [Project context](../CONTEXT.md) · [Audit trail](../AUDIT_TRAIL.md) · [Turn 03 verification](verification/turn-03.md)

Build Turn 03 adds an execution-scoped audit bundle to every case run, including failed and
partial runs. The runtime remains Python standard library only (pytest for tests), uses the
existing seven-agent protocol and fail-closed review gates, and never merges verdicts.

## Execution flow

1. `run_case()` creates a `TrialAudit` in the run directory. `trial_id` is a fresh
   `trial-<uuid4hex>` per execution; every logical model call gets a fresh
   `call-<uuid4hex>` `call_id`.
2. `context.json` and an empty `call_log.jsonl` are created immediately so a later provider,
   validation, review or runtime failure still leaves partial audit evidence.
3. Each model invocation (generation, repair/retry or pack review) records the sanitized
   system/user messages and additional visible context at the invocation boundary before the
   response is parsed. Provider request hashes are captured from the actual sanitized HTTP
   payload via a context-local observer; no request/response body is persisted.
4. `call_log.jsonl` is appended after each attempt with timing, status, validation/review
   outcome, retry status, actual provider-reported token usage when available and a sanitized
   error category. Provider failures are retried according to `max_retries` and each attempt is
   logged. Failed attempts/role records remain on disk; `results.json` and `report.md` are
   written only after all seven roles pass validation and assignment-aware review.
5. `run_case()` finalizes the audit bundle for both completed and failed statuses:
   deterministic context-isolation inspection, evidence traceability, runtime metrics and the
   checksum manifest. Optional progress events are emitted through a callback without importing
   Streamlit into the runtime.
6. The manifest is written last with SHA-256 checksums of all other whitelisted audit
   artifacts; it never checksums itself.

## Artifact schemas

All new artifacts use `schema_version: 2` and are sanitized before persistence. Legacy
artifacts without these files remain readable and are not silently reinterpreted.

### `context.json`

```json
{
  "schema_version": 2,
  "trial_id": "trial-...",
  "created_at": "UTC ISO timestamp",
  "updated_at": "UTC ISO timestamp",
  "redaction": {"enabled": true, "mode": "deterministic_secret_redaction", "limitations": "..."},
  "calls": [
    {
      "trial_id": "trial-...",
      "call_id": "call-...",
      "agent": "jon | tyrion | daenerys | grey_worm | kant | mill | arendt",
      "stage": "advocate | judge | pack_review",
      "attempt": 1,
      "parent_call_id": null,
      "timestamp": "UTC ISO timestamp",
      "system_message": "actual sanitized model-visible system message",
      "user_message": "actual sanitized model-visible user message",
      "additional_visible_context": {},
      "system_sha256": "...",
      "user_sha256": "...",
      "prompt_hash": "...",
      "input_hash": "...",
      "prompt_version": "prompt version string",
      "prompt_variant": "advocate | full | no_questions | name_only | bare | pack_review",
      "model": "requested model id",
      "requested_model": "configured model id, or the participant-assigned model id on a routed run",
      "responding_model": "provider-reported model id | null",
      "model_identity": "identity object {participant, requested_model, responding_model, status} | null",
      "provider": "mock | openai_compatible | ...",
      "execution_mode": "mock | live",
      "generation_settings": {"temperature": 0.7, "max_tokens": 1800, "reasoning_effort": null},
      "provider_request_sha256": "... | null",
      "provider_request_verification": "matched | mismatch | unavailable"
    }
  ]
}
```

`prompt_hash`/`input_hash` are SHA-256 of canonical `{system, user}` JSON after redaction;
`system_sha256`/`user_sha256` hash the stored sanitized strings. `provider_request_sha256`
hashes the sanitized request payload actually sent by `OpenAICompatClient`; verification is
`matched` only when its model and system/user messages equal the captured context, otherwise
`mismatch` (never reported as verified when unavailable).

`requested_model` is the model the call asked for (the configured model, or the
participant-assigned model on a routed Turn 07A run); `responding_model` is what the provider
reported, or `null` when nothing was reported (mock/curated clients report no model, which is
`unreported`, not a mismatch). `model_identity.status` is `match`, `mismatch`, `unreported` or
`not_applicable`. A `mismatch` on a routed run is an identity violation recorded in
`results.json` under `model_routing.identity_violations`, and by default the call is refused
rather than accepted from an unassigned model.

### `call_log.jsonl`

One JSON object per physical model attempt (including provider failures and retries), appended
incrementally:

```json
{
  "call_id": "call-...",
  "trial_id": "trial-...",
  "agent": "jon",
  "stage": "advocate | judge | pack_review",
  "attempt": 1,
  "attempt_kind": "generation | review | repair",
  "parent_call_id": null,
  "started_at": "UTC ISO timestamp",
  "ended_at": "UTC ISO timestamp",
  "duration_ms": 123.4,
  "model": "requested model id",
  "requested_model": "configured model id, or the participant-assigned model id on a routed run",
  "responding_model": "provider-reported model id | null",
  "model_identity": "identity object {participant, requested_model, responding_model, status} | null",
  "provider": "mock | openai_compatible | ...",
  "execution_mode": "mock | live",
  "status": "success | provider_error",
  "validation_outcome": "validated | validation_failed | review_failed | provider_error",
  "review_outcome": "passed | failed | not_requested | validation_failed | null",
  "retry_status": "accepted | retry_scheduled | exhausted | null",
  "error_category": "provider_http_error | ... | null",
  "usage_available": false,
  "input_tokens": null,
  "output_tokens": null,
  "total_tokens": null,
  "output_text": "public output text only, sanitized",
  "review_call_ids": ["call-..."]
}
```

Usage fields are populated only from provider-reported public usage metadata. Missing usage is
explicitly `usage_available: false` with `null` token fields and is never estimated. Hidden
reasoning/CoT fields are not requested for persistence and are dropped even if a provider
returns them.

### `isolation_report.json`

Nine deterministic checks (`ISO-01`–`ISO-09`) over the actual captured contexts and
provenance:

- `ISO-01`: all advocates receive the same charge-sheet prompt and no extra visible input.
- `ISO-02`: each advocate receives only its own assigned profile prompt.
- `ISO-03`: no advocate context contains another advocate's public output fragments.
- `ISO-04`: judges receive the same four valid arguments in the same recorded order.
- `ISO-05`: each judge receives its own assigned philosophical profile/prompt variant.
- `ISO-06`: no judge context contains another judge's ruling/reasoning fragments.
- `ISO-07`: reviewers receive only the permitted `assignment`, `input` and `draft` fields.
- `ISO-08`: trial/call identifiers are fresh and previous trial contexts are not reused.
- `ISO-09`: anonymous `bare` ablation prompts are identical across judge slots and
  identity-free.

Each check contains `id`, `description`, `status` (`PASS`, `FAIL` or `UNVERIFIED`),
`evidence`, `call_ids`, `failure_explanation` and, overall, `overall_status` plus explicit
limitations. These checks verify configured/captured information flow only; they do not prove
internal model independence, hidden provider behavior, semantic fairness or correctness.

### `evidence_trace.json`

Built from actual structured advocate arguments and judicial reasons, not reconstructed
templates. `facts` has entries for F1–F8 with the original fact text, source, citing agents,
referencing argument points, referencing judicial reasons, citation frequency and relevant call
IDs. `argument_to_evidence` and `judicial_reason_to_evidence` provide reverse lookup from
each claim to its cited fact IDs and call ID.

Each entry distinguishes:

- `citation_validity`: `valid`, `invalid` (unknown/malformed fact ID) or `uncited`;
- `semantic_support`: always `unverified` in deterministic output;
- `deterministic_flags` and `unsupported_claim_candidate`: structural/label leads only;
- `label_analysis`: explicit label markers and possible unlabeled predictive language.

`partial`/`run_status` make partial failed-run traces explicit. Deterministic trace cannot
prove that a cited fact semantically supports a claim; semantic support requires human review.

### `metrics.json`

Records `total_duration_ms` (wall clock), `provider_calls_duration_ms` (sum of monotonic
per-call durations), `application_overhead_ms` (their difference, including validation,
review, orchestration and filesystem work), counts for total/generation/review/retry/repair/
failed/provider-error/validation-failure/review-failure calls, per-agent duration and calls,
provider-reported token totals and availability, citation totals, isolation summary, and
optional cost. Cost is `available: false` unless explicit operator pricing is supplied and
actual usage exists; no prices are hardcoded.

### `manifest.json`

Contains `schema_version`, `case_id`, `trial_id`, `run_id`, `status`
(`completed`/`failed`), `execution_mode`, timestamps, `app_version`, best-effort git
commit/branch/working-tree state, charge-sheet/profile/prompt hashes, model config snapshots,
seed, advocate order shown to judges, review completeness, error category (failed runs), and
`artifact_checksums` (SHA-256 for every whitelisted artifact except `manifest.json` itself).
Checksums prove artifact integrity, not deterministic live generation or semantic truth.

### Role records, `results.json` and `report.md`

`advocates/<key>.json` and `judges/<key>.json` preserve role output, attempts, raw public
text, validation/review metadata and call IDs. They are written even for failed runs.
`results.json` and `report.md` are written only when the full case succeeds; they include
`trial_id` and schema-v2 provenance while keeping separate verdicts unmerged.

### Calibration templates

`tribunal/calibration.py` builds `claim_support_calibration` templates from
`evidence_trace.json` and `persona_fidelity_calibration` templates from persona evaluation
results. Human fields (`human_label`, `human_rationale`, `reviewer_id`, adjudication status)
remain empty/pending until a human records them via `record_human_review`. Agreement metrics
are explicitly unavailable until labels exist, and model/deterministic evaluations are not
treated as ground truth.

### Audit ZIP bundle

`tribunal.audit.export_audit_bundle(run_dir, out_path)` (and `build_audit_bundle`) creates a ZIP
containing only whitelisted top-level audit artifacts, role JSONs and optional
`results.json`/`report.md`/calibration files. Unrelated files, symlinks, absolute paths and
`..` traversal entries are excluded. Completed and failed runs are supported, and extracted
completed/failed bundles pass `verify_manifest`. The Streamlit app preserves bundle bytes in
`st.session_state["audit_bundle"]` before its temporary directory is removed.

## Sanitization and limits

- Credential-like strings (`sk-*`, `Bearer ...`, `authorization/api_key/token/secret/password`
  assignments) are redacted deterministically in captured prompts, role raw text, call logs,
  manifests and reports.
- Provider HTTP errors are reduced to status/host/category; raw response bodies, headers,
  credentials and hidden reasoning/CoT are never persisted.
- Deterministic redaction catches known patterns only; it cannot guarantee detection of
  arbitrary private text or prove semantic truth. Exact live payloads remain intentionally
  unpersisted beyond their sanitized hash and verification flag.
- `additional_visible_context` is for small sanitized visible metadata; the current pipeline
  passes `{}` and records structural routing via fields rather than model-visible markers.
- Historical `runs/` artifacts are untouched and do not contain these new files; they remain
  legacy/unreviewed as documented in [artifact inventory](artifact_inventory.md).

## Verification commands

Run offline from the project root (never use live providers for these checks):

```sh
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider

TMP=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python -m tribunal run --provider mock --repeat 2 --shuffle --out "$TMP/runs"
RUN=$(ls -d "$TMP"/runs/2* | sort | head -n 1)
PYTHONDONTWRITEBYTECODE=1 python - "$RUN" <<'PY'
import json, sys
from pathlib import Path
from tribunal.audit import verify_manifest, build_audit_bundle
run = Path(sys.argv[1])
print(json.dumps(verify_manifest(run), indent=2))
print("bundle_bytes", len(build_audit_bundle(run)))
PY

OUT="$TMP/batch" N_RUNS=2 REPS=2 ABL=2 EXTRA="--provider mock" \
  PYTHONDONTWRITEBYTECODE=1 bash scripts/run_all.sh

sha256sum -c /tmp/turn03_runs_full_before.sha256
```

`verify_manifest(run_dir)` returns `{ok, manifest_found, checked, missing, modified, ...}`
and reports `ok: false, manifest_found: false` for legacy runs with no manifest. Integrity
verification detects modified or missing artifacts; it does not prove generation
reproducibility or substantive correctness.
