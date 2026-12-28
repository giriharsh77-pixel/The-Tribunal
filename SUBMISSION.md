# The Tribunal — Academic Submission

## Project details

- **Title:** The Tribunal — A Multi-Agent AI Judicial Reasoning System
- **Author:** Harsh Giri
- **Roll number:** P20260009
- **Program:** MS in Artificial Intelligence, Plaksha University
- **GitHub:** <https://github.com/giriharsh77-pixel/The-Tribunal>
- **Application:** <https://the-tribunal-harsh.streamlit.app>

## Evaluation route

Follow the [evaluator guide](docs/evaluator-guide.md) to submit the built-in official charge
sheet and inspect either version in the same application. The offline demonstration makes
no provider requests. Live Version 2 may use operator-funded judge requests.

## Live execution evidence

The following observations come from two user-retained audit bundles reviewed on 28 December
2026. Each contains four accepted advocate submissions and three separate judicial rulings.

| Evidence | Version 1 | Version 2 |
|---|---|---|
| Prompt revision | `turn-10j1-v1` | `turn-10e-v1` |
| Distinct responding participant models | 1 | 7 |
| Requests including retries | 10 | 11 |
| Elapsed time | 88.4 seconds | 117.6 seconds |
| Auxiliary semantic reviews | 0 | 0 |
| Artifact checksums matched | 14 of 14 | 14 of 14 |
| Archived isolation checks | All applicable checks passed | ISO-01 and ISO-04 failed |

**Version 1.** The same model served all seven participants. Each final output passed
structural validation. ISO-07 was inapplicable because the standard policy skipped the
reviewer. The report correctly records that semantic and human review were not performed.

**Version 2.** The earlier trial used four free advocates and three operator-funded judges.
Its audit flagged retry inputs for Tyrion, Grey Worm and Mill. Manual reconstruction matched
each changed input to the original prompt, that participant’s previous draft and the recorded
correction instructions. The archived failures remain on record. The legacy semantic approval
flag contradicts the zero reviewer calls and should be disregarded. The later corrections
were tested offline. Version 2 has not been rerun on the corrected build.

The prompt revisions differ, so these trials cannot isolate the effect of model assignment.
Checksums establish internal consistency only. Neither run received independent human
verification. Neither archive is registered as an approved replay fixture.

## Local reproduction

```sh
git clone https://github.com/giriharsh77-pixel/The-Tribunal.git
cd The-Tribunal
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt

PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
python -m streamlit run streamlit_app.py
```

The Turn 10K.1 development run reported **321 passing offline tests**. These tests cover
application behavior. Provider availability and the quality of individual arguments require
separate assessment.

## Verification documents

- [Review provenance](docs/verification/turn-10k.md)
- [Judicial citations and retry isolation](docs/verification/turn-10j.md)
- [Hybrid model routing](docs/verification/turn-10i.md)

- [Turn 07B verification](docs/verification/turn-07b.md)
- [Turn 07C verification](docs/verification/turn-07c.md)
- [Turn 07A verification](docs/verification/turn-07a.md)
- [Turn 07 development record](docs/development/turn-07.md)
- [Turn 06C verification](docs/verification/turn-06c.md)
- [Turn 06C development record](docs/development/turn-06c.md)
- [Case-pack compliance matrix](docs/case-pack-compliance.md)
- [Requirements traceability](docs/requirements-traceability.md)
- [Runtime audit reference](docs/runtime-audit.md)
- [Deployment guide](docs/deployment.md)
- [Provider configuration](docs/provider-configuration.md)
- [Evaluation methodology](docs/evaluation-methodology.md)
- [Audit trail](AUDIT_TRAIL.md)

## Academic interpretation

The project demonstrates an auditable reasoning workflow, not empirical evidence that one
philosophical framework or model is correct. Synthetic mock results are plumbing demonstrations,
not live model-quality measurements. Deterministic checks establish structure and traceability,
while semantic truth and persona fidelity require independent human review.

## Known limitations

- Live providers can rate-limit requests. Actual billing was not independently verified.
- No human semantic verification or inter-rater calibration was completed.
- No approved recorded live trial exists.
- No formal WCAG/axe/screen-reader audit was completed.
- Process-local safeguards do not replace provider-side budgets or external authentication.
