# Build Turn 05B — Live reasoning reliability

## Observed failure

A genuine Gemini Tribunal execution on 23 December
2026 completed 26 provider calls in approximately
316 seconds.

Jon Snow and Tyrion passed after three attempts.

Daenerys and Grey Worm exhausted corrective retries
because of unsupported factual attribution and
unlabeled assumptions about Jon's motivations.

No provider errors occurred.

The judicial stage was correctly prevented.

## Objective

Improve grounded generation and correction reliability
without weakening evidence restrictions or judicial
independence.

## Acceptance criteria

- Preserve unaffected valid content during corrections.
- Distinguish motives and interpretations from facts.
- Maintain mandatory review gates.
- Preserve failed-run evidence.
- Verify corrections through offline regression tests.

## Turn 05B coding model handoff · 23 December 2026

The student reached the free coding-model limit and plans to resume in OpenCode with GPT-6.2 Astra. Confirm the actual provider and model ID from the session after the first successful run. Preserve the failed Gemini trial and review gates.

## Implementation and diagnosis · 23 December 2026

Development resumed from clean commit `f5d5556`. The OpenCode session identifies the
coding model as **GPT-6.2 Astra**, provider `openai`, ID `gpt-6.2-astra`.
This identifies the coding session only. The application still defaults to Gemini for
live calls and supports OpenRouter as an alternative.

Source: [failed trial](../../runs/recorded-approval/20261223-112401-gemini-helium__gemini-helium/),
generated on `23a01ba`. The twelve advocate drafts received fourteen review calls
(one additional reviewer attempt each for Grey Worm and Tyrion). The table summarizes
the reviewers' findings, not independent human findings:

| Advocate | Attempt 1 | Attempt 2: corrections and remaining/new findings | Attempt 3 |
|---|---|---|---|
| Jon | 9 findings: actual gain, institutional collapse, alternative labels, citation mismatches, unarmed/deceit admissions missing from substantive argument. | Admissions and alternatives addressed. Two findings: F5 refusal stated without “as I understood it”; F4 plan became a promise. | Qualified the refusal and plan; accepted. |
| Tyrion | 13: exclusive obedience, certainty about subsequent harm, institutional claims, Varys admission, incomplete alternative analysis and two controlling doubts. | Narrowed the forecasts, focused the doubt and expanded the alternatives. Four findings: unused F2, loyalty attributed to F1, categorical withdrawal outcomes, ambiguous “narrowest chance.” | Changed argument and open-question fields; accepted. |
| Daenerys | 9: questioned F7 love, called rival claim secret, inferred intentional exploitation, overlooked F5 plea, overstated F6, mismatched citations and speech admission basis. | Corrected love, claim and plea. Four findings remained: why Jon acted, supposed choice of secrecy/mixed motives, what he hoped to prevent, missing support for forecast executions. | Addressed those passages but also rewrote the first point: “death was the only remedy” asserted Jon's conclusion. One finding; exhausted. |
| Grey Worm | 10: fear treated as prediction, no alternatives, “defenseless,” unsupported citations, incomplete alternative costs and responsibility analysis. | Added the plea, expanded alternative costs. Seven findings included fear as motive, imagined orders, no public stand, exclusive force, certain chaos and omission of protection as a possible motive. | Revised position, argument, objection, doubt and open questions. Three findings: deceit as fact, no alternatives beyond the plea, actual political gain. Exhausted. |

The stage gate stopped correctly. Whole-draft rewrites exposed unrelated text to drift;
latest-only feedback also lost earlier qualifications. The isolation report separately
flags ISO-01 and ISO-07: repair inputs differed from the shared original and malformed
review retries did not match its JSON envelope. These flags are not provider failures
or proof that one advocate saw another's work.

`tribunal/prompts.py` now separates observation, judgment and local uncertainty, with
prosecution examples tied to F4–F7. The same boundary applies to judicial reasons and
objections. A reviewer supplies a path, claim, evidence, reason and correction type.
`tribunal/pipeline.py` accepts exact replacements for safely identified text or fact
fields, reconstructs against the last reviewed draft, then validates and reviews the
entire result against the original assignment. Raw replies remain available alongside
reconstructed patch attempts. Feedback stays local to the role across retries.
Global, missing or ambiguous paths request a full draft; the fallback checks for lost
sections/items and the reviewer still checks meaning and citation support.

**Resume decision:** fresh trials only. The old generator and reviewer prompts differ;
even the two accepted records cannot establish acceptance under these inputs. The
failed manifest's adjacent checksums do not independently authenticate a checkpoint.
Reuse would need a trusted manifest digest, exact generation/review inputs and settings,
accepted review chain and cross-trial provenance. No records are imported.
