# Turn 06B verification

Model provenance: `openai/gpt-5.6-luna-fast` (OpenCode), switched due to previous coding-model
quota limitations. Historical attribution is preserved.

Required checks: clean offline pytest, mock CLI smoke, isolation verification and Streamlit
AppTest. Results are recorded after execution; no live provider calls or secrets are permitted.
Remaining limitations are independent human semantic review, real-provider behavior and formal
accessibility audit.

Initial baseline: **149 passed, 15 failed**. After completing profile-aware fixtures,
malformed-admission handling, variant-aware mock/prompt outputs and curated admission IDs,
`PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider` returned
**164 passed in 58.79s**. This includes Streamlit AppTest and isolation checks. Mock CLI batch
with `--repeat 2 --shuffle` completed with two run directories and separate Judge A/B/C
verdicts. No live calls or credentials were used.

Historical runs were not edited. A documented release hash comparison remains recommended.
