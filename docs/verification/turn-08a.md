# Turn 08A Verification

## Offline results

- Focused public-free/runtime audit tests: **63 passed**
- Complete offline suite: **264 passed**
- Critical Ruff check: **passed**
- `git diff --check`: **passed**

## Scope

Provider failures now preserve sanitized categories and diagnostics without raw response
bodies, credentials, private reasoning, or payloads. Public-free limits support bounded
administrator settings for tokens, request timeout, and trial timeout. The diagnostic CLI
requires explicit authorization, one fixed free model, and one request; it was not executed.

The genuine deployed failure remains unresolved at root-cause level. Browser verification,
live diagnostics, and deployment were not performed.

## Diagnostic CLI correction results

- New diagnostic tests: **3 passed**
- Complete offline suite after correction: **267 passed**
- Critical Ruff check: **passed**
- `git diff --check`: **passed**

The CLI was verified only against mocked HTTP. No live diagnostic, secret access, paid
request, deployment, commit, or push was performed.

## Turn 08B verification

New diagnostic regressions passed **3 tests**. The complete offline suite passed **267 tests**;
critical Ruff and `git diff --check` passed. JSON/reasoning controls were verified only with
mocked HTTP. No live requests or credentials were used.

Next live advocate diagnostic commands, requiring explicit operator authorization:

```sh
python -m tribunal diagnose --mode advocate --model nvidia/nemotron-3.5-super-vl:free --confirm-live --max-tokens 8192 --json-mode --reasoning off
python -m tribunal diagnose --mode advocate --model nvidia/nemotron-3.5-super-vl:free --confirm-live --max-tokens 8192 --json-mode
```
