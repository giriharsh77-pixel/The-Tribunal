# Turn 05B verification · 23 December 2026

Baseline `f5d5556`, initially clean. The model/provider for development was
`openai/gpt-6.2-astra` in OpenCode. No commit was authorized. The prior live trial
used `gemini-helium` on `23a01ba`; its manifest reports `validation_rejection`,
12 generation calls, 14 review calls and 315.680 seconds. Neither a judge record nor
a case report was produced. See the [per-attempt analysis](../development/turn-05b.md).

All test commands below used `PYTHONDONTWRITEBYTECODE=1 TRIBUNAL_PROVIDER=mock
TRIBUNAL_LIVE_ENABLED=false`. Tests use scripted/mock clients or mocked HTTP.

| Check | Actual result |
|---|---|
| `python -m pytest -q -p no:cacheprovider tests/test_turn05b_repair.py` before implementation (first seven cases) | `7 failed in 0.49s` |
| Same command after first implementation | `7 passed in 0.28s` |
| Final targeted suite, including malformed scope and fallback admission loss | `9 passed in 0.33s` |
| `python -m pytest -q -p no:cacheprovider` | `141 passed in 48.75s` |
| Same full command in a fresh copy of tracked and nonignored working files, without `.env` or `runs/` | `141 passed in 46.26s` |
| `python -m ruff check --select E9,F63,F7,F82 tribunal tests streamlit_app.py` | `All checks passed!` |
| `EXTRA="--provider mock" OUT="$D/batch-final" N_RUNS=2 REPS=2 ABL=2 bash scripts/run_all.sh` in temporary output | Exit 0: two shuffled cases, stability, order, ablation, persona and facts |
| Sorted SHA-256 inventory of every file in `runs/`, compared before edits and after smoke | Byte-identical lists: 157 files, including all ten files in the specified failed execution |

Local evidence directory: `$TMPDIR/opencode/trb05b-ses_d662d61b9ffeDoCPNPT1HJHV7D/`
(`red.diff`, `red.log`, `final.diff`, `suite-final.log`, `fresh-final.log`,
`batch-final.log`, `runs.sha256`). The patch includes the untracked regression file.
SHA-256 of the tested runtime/test files relative to baseline:

```text
7baf1670fe3fda66a88ceaeb373fa24ee0ff2051d82ec4dedf7b4b66ead11544  tribunal/pipeline.py
71411090c2d4a3bbb343bd7853163700734da58893351f4a1088bad18490dad8  tribunal/prompts.py
dfedd015d8a4787386b1df1eb0ccd7637e18ac71373e59e2474da0341195f6df  tests/test_turn05b_repair.py
```

The tests exercise review decisions supplied by fixtures, reconstructed inputs,
isolation, bounded failure and withholding publication. They do not establish
live reviewer accuracy, human approval or an improved live pass rate. The
existing isolation inspector may flag legitimate retry context; its checks were
not relaxed. Fresh execution only. No live trial, fixture registration, push or
deployment was performed.
