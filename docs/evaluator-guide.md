# Professor Quick Start

[Open The Tribunal](https://the-tribunal-harsh.streamlit.app/) · [Review the two trial records](../SUBMISSION.md#live-execution-evidence)

The Tribunal evaluates the official TRB-JS-001 question: whether Jon Snow was justified in
killing Daenerys Targaryen. The dossier contains the official F1–F8 record and six open
questions.

1. Open **Case Dossier** and choose **Use official Jon Snow charge sheet**.
2. Click **Submit official charge sheet** and continue to **Live Courtroom**.
3. Select Version 1 (one LLM for all seven participants) or Version 2 (seven distinct
   participant LLMs), then inspect the assignment preview and readiness.
4. Execute only after the required confirmation is available.
5. Inspect four independent arguments and the three side-by-side judicial rulings.
6. Use evidence controls for F1–F8 citations and Audit Inspector for context isolation,
   call logs, provenance and downloadable audit bundles.
7. Use Research Lab for descriptive Version 1/Version 2 comparisons. Synthetic results
   are labelled and never combined with genuine live results.

## What to check

- For Version 1, check that the same responding model served all seven participants. For
  Version 2, check for seven distinct responding models. Compare the recorded identities with
  the assignments in **Audit Inspector**. A configured reviewer is outside the seven roles.
- Expect four advocate submissions and three separate rulings. Check each judge’s five
  answers and cited facts. A completed standard trial may show zero semantic reviews.
- Save the audit ZIP immediately, including after a failure. A failed run can contain partial
  evidence. Check the failure category before deciding whether to try again.
- To compare fresh trials, keep the same browser session, case and settings, wait for the
  cooldown, then select the other version. Use **Research Lab → Version Comparison** only
  when the two records meet the comparison checks.

Version 1 uses free models. With hybrid mode enabled, Version 2 can charge the operator for
judge requests. Provider availability varies. To explore without making requests, use the
offline synthetic demonstration. No external charge-sheet file is needed.

## Portable evidence limitation

Audit bundles are user-managed portable evidence. Imported bundles are validated for internal
integrity and displayed as untrusted; checksum agreement does not establish authenticity.
Automatic durable storage and full restored-session navigation remain unavailable.

Standard academic execution is reported as structurally complete but semantically unreviewed
when no auxiliary reviewer calls are configured. Enhanced semantic review is a separate
advanced mode and is not presented as equivalent controlled evidence.
