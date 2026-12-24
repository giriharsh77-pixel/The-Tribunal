# Turn 08A Development Record

GPT-5.6 Luna (`openai/gpt-5.6-luna`) implemented focused provider-failure diagnostics.
The genuine deployed Version 1 trial failed after four advocate provider errors with no
completed advocates or judges. The underlying cause was not established, so the record
remains provider-unavailable rather than claiming authentication, model, capacity, or
policy failure.

Corrections include sanitized category propagation, safe response metadata, configurable
public-free token/request/trial limits, and an explicit one-request diagnostic CLI. No live
calls, secrets, paid requests, deployment, commit, or push were performed.

## Diagnostic CLI correction

Independent runtime testing found that `diagnose` incorrectly accessed `args.provider` and
that its routed client lacked an out-of-band advocate route. Both were corrected without
adding routing metadata to prompts. Connectivity now validates JSON; advocate mode validates
the strict existing advocate schema; malformed output is handled safely. New tests verify
explicit authorization, one mocked request, routing, schema validity, and credential
redaction.

## Turn 08B continuation

The diagnostic CLI correction was extended to structured JSON and reasoning controls.
Connectivity and advocate diagnostics now validate JSON, and advocate output uses
`validate_advocate(parsed, key="jon", strict=True)`. Safe parser position, closing-brace,
finish, token, and output-length metadata is retained without provider bodies or reasoning.
The strict positive fixture includes tone, all required profile admissions, and six open
questions.
