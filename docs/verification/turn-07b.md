# Turn 07B verification

Coding provenance: OpenCode, `opencode/nemotron-3-5-super-vl` ("Nemotron 3.5 Super VL (free)"),
continuing Turn 07B after it was initiated by `opencode/mimo-v2.6-flash-free`
("MiMo-V2.6-Flash Free") and interrupted before completion. Historical model attribution
(GPT-6.2 Astra handoff, GPT-5.6 Luna Fast for Turns 06B/06C, MiMo-V2.6-Flash Free for Turn 07A)
is preserved in [CONTEXT.md](../../CONTEXT.md) and [AUDIT_TRAIL.md](../../AUDIT_TRAIL.md).
No live provider call, credential read, `.env` read, commit, push, deployment or historical
`runs/` edit was performed. The development coding model is independent of the Tribunal's
participant and reviewer models.

## Work recovered from MiMo (interrupted, committed at `f03ae95`)

- `tribunal/public_free.py`: server-side public free lane with `Settings.load(version=...)`,
  `PublicTrial`, shared `PublicQuota`, `PublicClient`, `PublicRoutedClient`, `readiness` and
  `version_readiness`.
- `tribunal/routing.py`: canonical model-identity normalization
  (`canonical_model_identity`, `MODEL_ALIAS_MAP`, `MODEL_VARIANT_SUFFIXES`), aggregate identity
  status (`aggregate_identity_status`, `IDENTITY_AGGREGATE_STATUSES`), per-participant
  `identity_report`, `client_type`, `participant_client`, canonical-aware duplicate rejection
  in `_multi_models`.
- `tribunal/audit.py`, `tribunal/pipeline.py`, `tribunal/provenance.py`, `tribunal/report.py`:
  identity and shared-quota capture in metrics, manifest and report.
- `tribunal/ui/state.py`: `execution_version` plumbing for `execute_trial`.

## Incomplete or defective work found

- `public_free` was single-model: no per-participant V1/V2 configuration.
- Quota tracked `client.used`/`client.deadline` per client (quota-multiplication risk across
  seven-plus-one clients).
- Duplicate detection compared raw strings only (aliases and `:free` variants not caught).
- No aggregate `VERIFIED`/`UNVERIFIED`/`FAILED`/`NOT_APPLICABLE` status existed.
- No canonical model-identity normalization existed.
- No version-aware zero-network readiness existed.

Three committed regressions failed against the interrupted state:

1. `MockClient` requires an out-of-band route when `client.complete()` is called directly
   (no route set by `invoke_client`).
2. `build_routed_client` requires an explicit `reviewer_model` for `multi_llm`.
3. Pytest site initialization sets `GEMINI_MODEL`/`TRIBUNAL_PROVIDER`, contaminating the
   private-Gemini resolution test.

## Failing-first evidence (genuine red runs)

At the interrupted checkpoint, `tests/test_turn07b_public_free.py` failed **37 failed, 11
passed** (collection and configuration/routing/identity/quota/audit/readiness regressions).
New regressions were written before each fix and run against the pre-fix state; no assertion
was weakened to reach green.

## Final offline results

- `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`
  — **239 passed in 60.46s** (baseline before this turn: **191 passed**; 48 Turn 07B
  regressions in `tests/test_turn07b_public_free.py`, all passing).
- Targeted: `tests/test_turn07b_public_free.py` — **48 passed**.
- `python -m ruff check` on changed files — introduces no new error categories
  (same default-rule categories as pre-existing untouched files).
- `python -m compileall -q tribunal` — passed.
- `git diff --check` — clean.

## Mock CLI smoke (temporary directory, explicit `--provider mock`)

```sh
python -m tribunal run --provider mock --execution-version single_llm \
  --model vendor/one-model:free --reviewer-model vendor/reviewer:free --out "$SMOKE/single"
python -m tribunal run --provider mock --execution-version multi_llm \
  --reviewer-model vendor/reviewer:free \
  --model-jon vendor/m-jon:free --model-tyrion vendor/m-tyrion:free \
  --model-daenerys vendor/m-daenerys:free --model-grey_worm vendor/m-grey_worm:free \
  --model-kant vendor/m-kant:free --model-mill vendor/m-mill:free \
  --model-arendt vendor/m-arendt:free --out "$SMOKE/multi"
```

Both exited 0 and produced one run directory each with separate verdicts
(NOT JUSTIFIED / JUSTIFIED / NOT JUSTIFIED) and no merged verdict.

On the `single_llm` run:
- `model_routing.execution_version = single_llm`,
  `distinct_participant_models = 1`,
  `reviewer_model = vendor/reviewer:free`,
  `identity_aggregate_status = NOT_APPLICABLE` (mock → `local_label`).

On the `multi_llm` run:
- `model_routing.execution_version = multi_llm`,
  `distinct_participant_models = 7`,
  `reviewer_model = vendor/reviewer:free`,
  `participant_models` maps all seven participants to distinct `vendor/model:free` ids,
  `identity_aggregate_status = NOT_APPLICABLE`.

`prompt_hashes` of the `single_llm` and `multi_llm` runs are equal, and both record
`prompt_version: turn-07a-v1` — identical prompts across versions.

Downstream commands on the routed run all exited 0:
`tribunal stability|order|ablation --provider mock --run <run> -n 2`, and
`tribunal persona|facts --provider mock --runs <single> <multi> --out <evals>`.

## Negative CLI check

```sh
python -m tribunal run --provider mock --execution-version multi_llm \
  --model-kant vendor/m-kant:free --out "$NEG"
```

Output:

```text
error: multi_llm is missing participant assignment(s): arendt, daenerys, grey_worm, jon, mill, tyrion.
EXIT=1
NO OUTPUT DIR
```

The assignment is validated before the run directory is reserved, so a rejected configuration
leaves no partial output behind.

## Shared quota verification

All seven participant clients and the reviewer client hold one `PublicTrial`: one lease, one
call budget (`TRIBUNAL_PUBLIC_MAX_CALLS`), one deadline, one 15-requests-per-60-seconds window,
one cooldown, one provider backoff and one concurrency guard. `quota.reserve` is atomic under
a lock; leases are released on success, failure, timeout, validation rejection and exception;
`Quota exhausted` and `Trial already running` block every participant, not only the caller.

## Model identity verification

Aggregate statuses: `VERIFIED`, `UNVERIFIED`, `FAILED`, `NOT_APPLICABLE`. A missing
responding model never produces `VERIFIED`; canonical normalization collapses `:free`, `:nitro`,
case and separator variants; documented aliases (`MODEL_ALIAS_MAP`) prevent equivalent spellings
from counting as distinct; `multi_llm` rejects canonically duplicate assignments. Mock/curated
(local_label) runs report `NOT_APPLICABLE`.

## Version-aware readiness

`readiness(version=...)` and `version_readiness(...)` make zero network calls and report
sanitized reasons for each version independently: `Configuration required`, `Confirmation
required`, `Trial already running`, `Cooldown active`, `Quota exhausted`,
`Temporarily unavailable` (provider backoff / identity mismatch / unverified identity), and
`Ready`. An incomplete Version 2 never disables a correctly configured Version 1.

## Audit and provenance

Routed runs capture in context, call log, metrics, manifest and report: execution version,
participant-to-model mapping, reviewer model, requested/responding model identities,
per-call and aggregate identity status, distinct requested/verified participant counts,
shared-quota consumption (one lease for all seven plus the reviewer), retry/failure counts,
elapsed time, provider-reported token usage (never estimated), prompt version and hashes,
and validation/review outcomes. Failed executions preserve partial audit evidence without
`results.json`/`report.md`; completed artifacts are never published for incomplete trials.
API keys never appear in artifacts.

## Historical and security integrity

- `find runs -newermt '2026-12-24' -type f` → **0 files**; `git ls-files runs` → **0 tracked
  files**. No historical artifact was modified.
- `git status --porcelain` shows only `tests/test_turn07b_public_free.py` (untracked, the
  Turn 07B regression file).
- No `.env` was opened; no API key, token or provider response body appears in any changed
  file. Test credentials are obvious fake strings (`fake-public-only`,
  `vendor/one-model:free`, etc.).

## Remaining limitations

Live provider execution, real cross-vendor responding-model identity, billing/quota behavior,
per-participant credential provisioning and Streamlit UI version selection (Turn 07C) were not
exercised in this turn. Deterministic identity checks cannot prove semantic independence
between models, and provider availability is not claimed without a live call. No deployment or
live verification has occurred.
