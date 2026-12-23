# Turn 06C verification

Coding provenance: OpenCode, `openai/gpt-5.6-luna-fast`; model switch due to previous
coding-model quota limitations. Historical model attribution is preserved.

## Exact offline results

- `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`
  — **167 passed in 72.86s**.
- `python -m ruff check --select E9,F63,F7,F82 tribunal tests streamlit_app.py`
  — **All checks passed**.
- Mock batch `python -m tribunal run --provider mock --repeat 2 --shuffle --out ...`
  — passed; two run directories, each with four advocates and three separate judge verdicts.
- Stability, order-effect and all-four-variant ablation experiments — passed with synthetic,
  non-empirical labels.
- Offline persona and fact-discipline evaluations — passed with explicit same-model and
  human-verification limitations.
- `python -m compileall -q tribunal streamlit_app.py` — passed.
- Documentation-only finalization rerun:
  `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`
  — **167 passed in 56.78s**; critical Ruff checks — **All checks passed**.

## Contract and asset checks

The strict full-profile contract now uses shared `MANDATORY_ADMISSION_IDS`; prompts publish IDs,
schemas include `id`, and malformed/null/string/nested entries, missing IDs, duplicate IDs and
unknown IDs return validation errors. Legacy optional-field validation and ablation compatibility
remain intact. The official DOCX relationships yielded seven hyperlink targets, all represented
in `profiles.BIBLIOGRAPHY` and the dossier.

All four prompt variants were inspected: bare is byte-identical and identity-free; no-questions
omits assigned-question instructions/output requirements; name-only contains only intended judge
identity; full retains the assigned question block. No live provider calls, secrets, commits,
pushes, deployments or historical-run modifications occurred.

## Remaining limitations

No live provider behavior, real responding-model identity, billing/quota behavior, deployment
Secrets or genuine recorded fixture was exercised. Human semantic/persona verification,
inter-rater calibration, formal WCAG/axe/screen-reader review and release hash comparison remain
operator tasks. The 177 existing ignored files under `runs/` were not modified; no `runs/` files
are Git-tracked in this repository.
