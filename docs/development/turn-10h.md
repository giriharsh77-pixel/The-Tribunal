# Turn 10H development log

Turn 10H adds a minimal server-only policy: only Version 2 Kant may use the exact
`openai/gpt-4.1-mini` identifier when explicitly enabled. Paid calls reuse the existing
OpenRouter endpoint and key, reserve conservative reference-priced budget before dispatch,
and retain shared call/deadline protections. Durable accounting across replicas is unavailable
and is not claimed.

Verification was offline-only; no credentials, paid calls, deployment, commit or historical-run
edit was used.
