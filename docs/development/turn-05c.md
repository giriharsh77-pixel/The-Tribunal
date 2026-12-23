# Build Turn 05C — Semantic review consistency

## Live execution findings

Gemini with low reasoning effort completed 12 calls
without provider errors.

Three of four advocates passed.

Daenerys exhausted retries because the reviewer
identified previously existing evidence problems
during successive reviews.

The targeted correction mechanism preserved
unaffected fields as intended.

## Objective

Improve comprehensive review coverage, distinguish
profile instructions from factual evidence and
reduce unsupported factual claims.

Preserve strict validation and judicial independence.

## Attempt comparison

Source: [Daenerys's role record](../../runs/turn-05b-low-reasoning/20261223-121731-gemini-helium__gemini-helium/advocates/daenerys.json).
The saved metrics count six generation calls and six review calls. Jon, Tyrion and
Grey Worm passed. No judge ran.

| Attempt | What changed | What the reviewer found |
|---|---|---|
| 1 | Initial draft | `/position` and `/closing` reported fear as Jon's motive. F5 establishes Tyrion's warning. |
| 2 | Only those two fields were replaced. | `/argument/2/point` still treated using trust to gain access as established intent. That sentence was already in attempt 1. |
| 3 | Only `/argument/2/point` changed, labeling the trust claim as interpretation. | The same point still said Jon did not attempt restraint or withdrawal; the closing still said he tried no other way. Both claims predated the patches. `/admissions/4/basis` had remained `agreed_fact` throughout: F1 establishes command of forces, while danger to opponents is inferred. Retries exhausted. |

The second and third reviews exposed omissions from earlier reviews. The final
three findings included two previously edited fields and one untouched field.
Patching additional fields speculatively would have defeated the preservation guarantee.

## Implemented · 23 December 2026

OpenCode coding session: GPT-6.2 Astra (`openai/gpt-6.2-astra`); baseline `bb3bd0a`.
Prompt version `turn-05c-v1` requires a field-by-field review with all findings in
one response, including separate paths for repeated claims and separate findings
for different faults at the same path. It retains the existing three-category
JSON contract. Generators check each field for evidence support before submission;
repairs address the whole affected field. All valid reconstructed drafts still
go through the same independent assignment review.

Official profiles remain intact. The prompt distinguishes profile-only admissions
from direct facts, facts supporting an inference, and independently supported HBO
events. The validator rejects nonempty fact lists on profile-only admissions.
The curated Daenerys example now distinguishes F1 capability from inferred danger
and acknowledges the F5 plea without claiming that Jon tried no alternative.

The CLI already bounded requested retries by the server setting. The courtroom
now passes that setting instead of implicitly requesting two even when four were
configured. The default remains two, the hard ceiling five, and the independent
call budget still applies. See [offline verification](../verification/turn-05c.md).
