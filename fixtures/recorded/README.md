# Approved recorded-trial fixtures (read-only replay)

This directory holds **approved, sanitized, genuinely generated live** completed
trials for read-only replay in the Live Courtroom. Replay makes **zero model
calls** and never modifies a fixture.

The default registry ships **empty** (`index.json` has `"fixtures": []`) so the
app shows an honest unavailable state rather than pretending a recorded trial
exists. Turn 05 did not run or register a fake live fixture.

## 1. Produce an authorized live run (operator only)

Before running, an authorized operator must configure live policy server-side:
explicit provider, that provider's key/model, `TRIBUNAL_LIVE_ENABLED=true`,
`TRIBUNAL_ALLOWED_OPERATORS`, trusted `TRIBUNAL_OPERATOR_ID`, call/timeout limits
and provider-side budgets. See [docs/deployment.md](../../docs/deployment.md) and
[provider configuration](../../docs/provider-configuration.md). Never put keys in
shell history shared with others or in committed files.

With server-side environment variables already set safely by the operator, the
exact minimal authorized Gemini run command is:

```sh
TRIBUNAL_PROVIDER=gemini \
GEMINI_MODEL="$GEMINI_MODEL" \
PYTHONDONTWRITEBYTECODE=1 \
python -m tribunal run --provider gemini --repeat 1 --out runs/recorded-approval
```

The expected live environment also contains `GEMINI_API_KEY`,
`TRIBUNAL_LIVE_ENABLED=true`, `TRIBUNAL_ALLOWED_OPERATORS` and
`TRIBUNAL_OPERATOR_ID`; those values are supplied server-side and never copied
into this repository. The CLI asserts the same live policy as the web UI before
creating a provider client. For an authorized OpenRouter run, substitute
`--provider openrouter` and configure only `OPENROUTER_API_KEY` /
`OPENROUTER_MODEL` (never send Gemini credentials). Batch runs additionally
require `ALLOW_LIVE=1` and an explicit provider in `EXTRA`.

Record the exact command, date, operator authorization, provider, model ID,
prompt version, limits and call count outside the sanitized fixture. A normal
completed case has at least 14 provider calls before retries. Abort and do not
approve a run that is failed, incomplete, synthetic or not genuinely live.

## 2. Validate artifacts and sanitize before approval

Keep the completed schema-v2 output directory (`results.json`, `report.md`,
`manifest.json`, `metrics.json`, `context.json`, `call_log.jsonl`,
`evidence_trace.json`, `isolation_report.json`, `advocates/`, `judges/`).

Validate manifest/artifact integrity first:

```sh
python - <<'PY'
from pathlib import Path
from tribunal.audit_bundle import verify_manifest

run = Path("runs/recorded-approval/<completed-run-directory>")
assert (run / "manifest.json").is_file()
report = verify_manifest(run)
assert report["ok"] is True, report
print("manifest integrity OK:", run)
PY
```

Review **every** artifact manually for secrets, credentials, `.env` values,
authorization headers, provider response bodies, private user text, private
server paths and unintended metadata. The pipeline already sanitizes context and
errors, but deterministic redaction is pattern-based and cannot prove arbitrary
private text was removed. A useful lead scan (not proof) is:

```sh
grep -R -I -n -E '(GEMINI_API_KEY|OPENROUTER_API_KEY|TRIBUNAL_API_KEY|sk-|AIza|Bearer |Authorization:)' \
  runs/recorded-approval/<completed-run-directory> || true
```

If any value must be removed or sanitized, do not silently patch files after
finalization. Prefer rerunning with the offending source removed. When a
non-credential private value must be redacted for approval, record the exact
sanitization edit, update that artifact's checksum in `manifest.json`, and then
recompute `manifest_sha256` below. Never alter verdicts, statuses, model
identity, review provenance or execution mode; the recorded fixture must remain
a truthful copy of the genuine completed live run. The exercise leader must see
the edit record and approve it.

## 3. Exercise-leader approval

Have the exercise leader approve the specific sanitized fixture after reviewing
the artifacts. Record at minimum:

- `approved_by`: exercise leader's role/name as authorized to display;
- `approved_at`: ISO date (for example `2026-12-23`);
- `source_note`: sanitized origin description, including any documented
  sanitization edit and the live provider/model identity.

Do not register a fixture without explicit approval. Never fabricate approval
metadata or a fake live fixture.

## 4. Copy and compute `manifest_sha256`

Copy the completed, approved run into a new subdirectory of this folder (for
example `fixtures/recorded/trb-js-001-live-01/`). Do not use symlinks or `..`
paths. Compute the SHA-256 of that fixture's unchanged `manifest.json`:

```sh
python - <<'PY'
from pathlib import Path
import hashlib

manifest = Path("fixtures/recorded/trb-js-001-live-01/manifest.json")
print(hashlib.sha256(manifest.read_bytes()).hexdigest())
PY
```

## 5. Register in `index.json`

Add one entry to `fixtures/recorded/index.json` using schema version 2. Keep the
default empty list if no fixture is approved yet.

```json
{
  "schema_version": 2,
  "fixtures": [
    {
      "id": "trb-js-001-live-01",
      "directory": "trb-js-001-live-01",
      "title": "Approved live Tribunal trial",
      "approved_by": "Course exercise leader",
      "approved_at": "2026-12-23",
      "manifest_sha256": "<64-hex sha256 of manifest.json>",
      "source_note": "Sanitized completed live run approved for replay."
    }
  ]
}
```

`manifest_sha256` is the exact 64-character lowercase hex digest of
`manifest.json`. If any sanitized edit was approved in step 2, compute the hash
only after the documented checksum/manifest update.

## 6. Verify loader gates and zero-call replay

Run the validation and replay loader check. The loader never creates a provider
client and makes zero model calls:

```sh
python - <<'PY'
from pathlib import Path
from tribunal.audit_bundle import verify_manifest
from tribunal.recorded import load_approved_fixtures

fixture = Path("fixtures/recorded/trb-js-001-live-01")
assert verify_manifest(fixture)["ok"] is True
views = load_approved_fixtures()
assert len(views) >= 1, "approved fixture did not pass loader validation"
view = views[0]
assert view["summary"]["approved_by"]
assert view["manifest"]["execution_mode"] == "live"
assert all(judge["output"]["verdict"] in ("JUSTIFIED", "NOT JUSTIFIED")
           for judge in view["results"]["judges"].values())
print("approved fixture loaded for zero-call replay:",
      view["summary"]["id"], view["summary"]["manifest_sha256"])
PY
```

Finally open the Live Courtroom in the Streamlit app and confirm the recorded
replay section displays the fixture with approval metadata, manifest hash,
model identity, separate judge verdicts, evidence trace and call log, and that
no model call is made on render/navigation. The Research Lab may also list the
approved fixture as a read-only approved source.

## Loader validation

A fixture is displayed only when **all** checks pass:

- listed in `index.json` with schema version 2 and complete approval metadata;
- directory and every artifact resolve inside `fixtures/recorded` with no
  symlink component or path traversal;
- `manifest.json` SHA-256 matches `manifest_sha256` in the approval index;
- `verify_manifest` confirms every recorded artifact checksum;
- the manifest and results record `status: completed`, `reviewed: true`,
  `schema_version: 2` and `execution_mode: live`;
- four advocates and three separate judge verdicts are present.

Mismatched/tampered fixtures, mock/synthetic fixtures and failed runs are
rejected. Re-save the fixture if a pending model/artifact showed a false
warning; never edit historical runs in `runs/`. The default registry remains
empty in Turn 05 because no live trial was authorized or executed.
