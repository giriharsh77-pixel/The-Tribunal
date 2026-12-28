# The Tribunal — Academic Submission

## Project details

- **Title:** The Tribunal — A Multi-Agent AI Judicial Reasoning System
- **Author:** Harsh Giri
- **Roll number:** P20260009
- **Program:** MS in Artificial Intelligence, Plaksha University
- **GitHub:** <https://github.com/giriharsh77-pixel/The-Tribunal>
- **Application:** <https://the-tribunal-harsh.streamlit.app>

## What to demonstrate

1. Open the application at the URL above.
2. Start on **Case Dossier** and inspect the charge sheet, F1–F8, evidence rules,
   six open questions, profiles and bibliography.
3. Click **Run offline synthetic demonstration**. This requires no credentials and makes
   no provider calls.
4. Inspect **Arguments** for four independent advocates, admissions and open questions.
5. Inspect **Judicial Chamber** for three separate philosophical rulings.
6. Open **Research Lab** to view experiment/evaluation artifacts and their synthetic labels.
7. Open **Audit Inspector** to inspect provenance, context isolation and downloadable artifacts.
8. Explain that **Recorded Replay** is honestly unavailable because no approved genuine live
   fixture exists.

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

Verified offline result (Turn 07C): **260 passed** in each of two complete offline runs;
the Turn 07C UI module passed **21 tests**. Turn 07A: **191 passed in 56.00s**, with critical Ruff checks
passing. Turn 07B adds public free-only dual-version execution: **239 passed in 60.46s**
(191 baseline + 48 Turn 07B regressions), with mock CLI smoke for both versions,
shared-quota protection and identity verification. Turn 06C submission snapshot was
**167 passed in 72.86s**. All are offline evidence only; no live provider call was made.

## Verification documents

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

- No live provider call or paid request was made.
- No human semantic verification or inter-rater calibration was completed.
- No approved recorded live trial exists.
- No formal WCAG/axe/screen-reader audit was completed.
- Process-local safeguards do not replace provider-side budgets or external authentication.

## Release preparation

No commit, push or deployment was performed during documentation preparation. Before submission,
review `git diff --check`, inspect the staged file list, confirm no credentials or generated
`runs/` artifacts are staged, and run the offline suite again.

Turn 07D adds a descriptive Research Lab Version Comparison view. It is limited to completed
same-session, same-mode records, does not combine synthetic and live measurements, and does
not claim statistical significance or model superiority. Browser/live verification remains
unperformed.

Turn 07E contract verification corrected comparison field mappings against genuine routed
mock artifacts and added integration coverage for seven-role assignments, canonical identity
fields, audit counts, and evidence traces. Offline suite result: **264 passed**. No live or
browser verification was performed.

Turn 08A documents the genuine failed OpenRouter Version 1 trial and adds offline-tested
provider failure diagnostics. No live diagnostic or successful live result is claimed.

Turn 10H hybrid execution is documented as an unverified, operator-authorized deployment option; no paid live request was made.
