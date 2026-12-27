# Turn 10A Verification

- Focused tests: **23 passed**
- Full offline suite with CI settings: **290 passed**
- Ruff critical checks: **passed**
- `git diff --check`: **passed**

The new tests are `tests/test_turn10a_repair_recovery.py` and
`tests/test_turn10a_routing.py`. The genuine 27 December live failure remains evidence only;
no live rerun was attempted. Shared rate-limit waiting and participant-specific failure UI
remain future reliability work.

## Turn 10B verification

Turn 10B focused behavioral tests passed, including repair fallback and deterministic quota
waiting. Full CI-style offline verification passed after preserving legacy fail-fast behavior
for the default production sleeper.

Turn 10B.1 changed production active-reservation behavior from fail-fast to bounded waiting;
legacy immediate-rejection coverage was narrowed to explicitly injected nonblocking waits.
