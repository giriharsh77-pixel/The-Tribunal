# Turn 10G verification

Offline regressions cover one 429 recovery, absent `Retry-After`, bounded persistent 429
failure, token-budget validation, Flint escalation and reasoning omission, shared reservations,
free-only pricing and disabled fallback. The deployed 400/429 evidence is recorded separately;
these tests are simulations and do not claim live provider success.
