# Turn 06C development record

Model provenance: this turn is being performed in OpenCode with
`openai/gpt-5.6-luna-fast`, switched because of previous coding-model quota limitations.
Historical model attribution is preserved. No live calls, secrets, historical-run edits,
commit, push or deployment are permitted.

## Section 1 — admission-ID contract

Completed. `tribunal.validate.MANDATORY_ADMISSION_IDS` is the shared source of truth for all
four advocates. `prompts.ADVOCATE_SCHEMA` includes `id`; each advocate system prompt publishes
its exact IDs and explains that IDs establish structural coverage only. Strict validation checks
missing sections, missing/duplicate/unknown IDs, malformed entries and profile-specific coverage,
while legacy validation remains optional-field compatible. Added `tests/test_turn06c_contract.py`
covering all four advocates, malformed entries and mock responses. Targeted result:
`3 passed`.

## Resume point

Remaining sections: curated evidence/doubt audit, variant-aware curated ablation verification,
report/status audit, targeted repair verification, full offline and UI/provider smoke checks,
official asset-pack matrix updates, and release-readiness documentation.

## Section 2 — structural and semantic-review gates

Completed offline. Full pytest passed with `167 passed in 72.86s`; this includes the prior 164
tests and the three contract regressions. Targeted repair regressions pass and preserve
whole-draft reconstruction/review behavior. Structural validation remains separate from the
assignment reviewer; an empty simulated review cannot make malformed strict output valid.

## Section 3 — curated evidence and judicial doubts

The curated demo retains profile-only admissions as `role_profile_instruction` with empty
independent fact lists and labels inferences/predictions/counterfactuals separately. Prompt
guidance explicitly limits F1/F5/F6/F7 claims and prohibits treating forecasts or untried
alternatives as established facts. Kant, Mill and Arendt doubts were inspected; each names an
assumption whose change could reverse or materially strengthen the recorded verdict without
prescribing a verdict.

## Section 4 — ablation and research checks

Verified offline with prompt inspection and mock CLI experiments. `full`, `no_questions`,
`name_only` and `bare` all execute; bare prompts are byte-identical and identity-free, while
no-questions output omits assigned questions. Stability, advocate-order, ablation, persona and
fact-discipline artifacts are marked synthetic/non-empirical and human verification remains
`not_performed`.
