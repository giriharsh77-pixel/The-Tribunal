# Turn 05C verification · 23 December 2026

Starting revision: `bb3bd0a`. All execution in this turn used offline fixtures
or mock clients. The historical 12-call Gemini trial is the diagnostic input,
not a test of the new prompts. [Attempt comparison](../development/turn-05c.md).

| Check | Observed result |
|---|---|
| New tests before implementation | `4 failed, 1 passed in 2.97s` |
| Same targeted tests after implementation | `5 passed in 3.35s` |
| Full offline suite, including all previous regressions | `146 passed in 47.34s` |
| Critical Ruff checks | `All checks passed!` |
| Mock batch: two shuffled trials, stability, order, ablation, persona, fact discipline | All six stages completed; exit 0 |
| Historical integrity | SHA-256 verified for all 177 baseline files under `runs/` |

```sh
export PYTHONDONTWRITEBYTECODE=1 TRIBUNAL_LIVE_ENABLED=false TRIBUNAL_PROVIDER=mock
python -m pytest -q -p no:cacheprovider tests/test_turn05c_review.py
python -m pytest -q -p no:cacheprovider
python -m ruff check --select E9,F63,F7,F82 tribunal tests streamlit_app.py
OUT="$D/batch" N_RUNS=2 REPS=2 ABL=2 EXTRA='--provider mock' bash scripts/run_all.sh
```

The original red failures were reviewer field coverage, the curated military-power
basis, acceptance of borrowed citations for profile-only admissions, and failure
to use four configured retries in the courtroom. The two-retry exhaustion case
already passed. The scripted courtroom test returns simultaneous findings, then
later findings on existing text. It checks the complete reconstructed draft,
preservation of all five admissions, and that judging proceeds only after
acceptance. It does not measure live reviewer recall or establish semantic truth.

`D` was `$TMPDIR/opencode/trb05c-ses_d662d61b9ffeDoCPNPT1HJHV7D`.
`tested.diff` (SHA-256 `e5c62aa6e2e373a67ad7faa115474e1238d6307a04b7e6a8fdb90c654e9c181d`)
and `tested.sha256` record the evaluated source and new test relative to the baseline;
`red.log`, `full.log`, `batch.log`, `runs.sha256` and `hash-check.log` contain local
verification evidence. No live call, credential access, commit or push.
