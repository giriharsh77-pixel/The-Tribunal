# Approved recorded-trial fixtures (read-only replay)

This directory holds **approved, sanitized, genuinely generated live** completed
trials for read-only replay in the Live Courtroom. Replay makes **zero model
calls** and never modifies a fixture.

The default registry ships **empty** (`index.json` has `"fixtures": []`) so the
app shows an honest unavailable state rather than pretending a recorded trial
exists.

## Approval and import process

1. Run a real live trial with explicit operator confirmation and keep the
   completed output directory (schema-v2 `results.json`, `report.md`,
   `manifest.json`, `metrics.json`, `evidence_trace.json`, `isolation_report.json`,
   `context.json`, `call_log.jsonl`, `advocates/`, `judges/`).
2. Confirm and document that the run is **sanitized**: no API keys, `.env`
   values, authorization headers, provider response bodies, private user text or
   server filesystem paths remain. The loader also applies deterministic secret
   redaction before display, but deterministic redaction is not proof that
   arbitrary private text was removed.
3. Have the exercise leader approve the specific fixture (`approved_by`,
   `approved_at`, `source_note`) after reviewing the sanitized artifacts.
4. Copy the completed run into a new subdirectory of this folder (for example
   `fixtures/recorded/trb-js-001-live-01/`). Do not use symlinks or `..` paths.
5. Compute `sha256` of that fixture's `manifest.json` and add an entry to
   `index.json`:

```json
{
  "schema_version": 2,
  "fixtures": [
    {
      "id": "trb-js-001-live-01",
      "directory": "trb-js-001-live-01",
      "title": "Approved live Tribunal trial",
      "approved_by": "Course exercise leader",
      "approved_at": "2026-12-22",
      "manifest_sha256": "<64-hex sha256 of manifest.json>",
      "source_note": "Sanitized completed live run approved for replay."
    }
  ]
}
```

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
warning; never edit historical runs in `runs/`.
