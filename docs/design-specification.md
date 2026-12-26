# Design Specification — Turn 09A

## User flow

Users open Case Dossier, submit the official TRB-JS-001 sheet or a validated equivalent
JSON, configure a version and mode, run the Tribunal, inspect four arguments and three
separate judgments, then use Research Lab and Audit Inspector. Invalid uploads remain on
the dossier with actionable errors; failed trials remain failures with partial evidence.

```mermaid
flowchart LR
 A[Submit case] --> B[Configure Tribunal] --> C[Hear arguments] --> D[Inspect judgments] --> E[Research and audit]
 A -->|invalid| A
 C -->|failed| F[Inspect failure and audit bundle]
```

## Information hierarchy

The dossier presents the question and submission state first, configuration second, and
full evidence/profile detail afterward. Courtroom readiness and the one relevant action
come before progress details. Results show arguments and independent judicial rulings
before technical audit details.

## Interaction model

Official template download, upload, validation, preview, submission, reset, navigation,
and downloads make no provider calls. Version selection clears stale confirmations.
Execution uses the existing shared pipeline and safeguards; Audit Inspector exposes
sanitized artifacts and failed-run evidence.

## Feedback

The interface distinguishes pending submission, configuration unavailable, running,
completed, and failed states. Failures show sanitized categories, available trial IDs and
recovery/audit actions. Synthetic demonstrations remain explicitly labelled and separate
from live observations.
