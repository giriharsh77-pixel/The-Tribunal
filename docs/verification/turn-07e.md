# Turn 07E Verification

GPT-5.6 Luna (`openai/gpt-5.6-luna`) performed a focused comparison-contract correction.

## Confirmed contract evidence

Genuine offline routed mock executions produced `results.json`, `metrics.json`,
`manifest.json`, `evidence_trace.json`, `isolation_report.json`, and `call_log.jsonl`.
The comparison now consumes canonical fields including `identity_aggregate_status`,
`distinct_requested_participant_models`, `distinct_verified_participant_models`,
`advocate_order_shown_to_judges`, and audit `counts`. Real Version 1 output had seven
assignments to one model; real Version 2 output had seven assignments to seven models;
both recorded 14 model calls and complete F1–F8 evidence traces.

## Results

- Focused Turn 07E tests: **4 passed**
- Turn 07C/07D/07E tests: **25 passed**
- Complete offline suite: **264 passed**
- Critical Ruff check: **passed**
- `git diff --check`: **passed**
- Historical `runs/` paths modified: **none**

## Corrections and limitations

Malformed assignments, wrong versions, failed trials, and failed/unverified identities are
not presented as controlled comparisons. Missing evidence, verdicts, tokens, costs, and
provenance remain unavailable rather than zero. Synthetic comparisons remain descriptive.
No live calls, browser verification, semantic human review, deployment, commits, or pushes
were performed.
