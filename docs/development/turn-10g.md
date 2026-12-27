# Turn 10G development log

Turn 10G responds to genuine deployed Version 2 evidence: Flint exhausted its 8,192-token
completion, while Gemma returned HTTP 429 without `Retry-After`. The correction keeps the
shared public lease and adds one bounded provider recovery attempt per participant.

`TRIBUNAL_PUBLIC_MODEL_MAX_TOKENS` is an optional JSON mapping of fixed free model IDs to
ceilings. The global default remains 8,192; Flint may recover once at 16,384. No live calls,
credentials, deployment, commit or historical-run edits were used during development.
