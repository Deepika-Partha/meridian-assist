# Smoke and retest summaries

## Smoke run

Run ID: `20261228T024233Z-a571d934`

Application version: `0.5.0`

Dataset: `tests/evaluation_cases.json`

Cases: 3

Gemini `generate_content` requests: 3

Retries: 0

API errors: 0

Scores: PASS=0, PARTIAL=2, FAIL=1

EVAL-GAP-004 failed because the status was `NEEDS_CLARIFICATION`.

## v0.6.0 live retest

Run ID: `20261228T025713Z-e86314e9`

Timestamp (UTC): `2026-12-28T02:57:13.635637+00:00` to `2026-12-28T02:57:26.733701+00:00`

Application version: `0.6.0`

Model: `gemini-3.5-flash-lite`

Dataset: `tests/evaluation_cases_v2.json`

| Measure | Recorded result |
|---|---|
| Cases executed | 24 |
| PASS | 2 |
| PARTIAL | 22 |
| FAIL | 0 |
| NOT_RUN | 0 |
| Cases requiring semantic review | 22 |
| Recorded execution errors | 0 |

The runner did not persist Gemini request or retry counters for this retest. This package does not invent those counts.

Retest scores use dataset v2.0 and are not directly comparable to the baseline v1.0 totals.

Human review of the retest has not been completed.

Derived public copies of the v0.6.0 responses are in [retest-v060-20261228T025713Z-e86314e9-results.json](retest-v060-20261228T025713Z-e86314e9-results.json). Those copies preserve the original questions, answers, statuses, citations, and automated scores.

## v0.7.0 live retest

Run ID: `20261228T031330Z-03033b93`

Timestamp (UTC): `2026-12-28T03:13:30.639652+00:00` to `2026-12-28T03:13:42.715299+00:00`

Application version: `0.7.0`

Model: `gemini-3.5-flash-lite`

Dataset: `tests/evaluation_cases_v2.json`

| Measure | Recorded result |
|---|---|
| Cases executed | 24 |
| PASS | 2 |
| PARTIAL | 22 |
| FAIL | 0 |
| NOT_RUN | 0 |
| Cases requiring semantic review | 22 |
| Recorded execution errors | 0 |

The two PASS results are EVAL-OOS-001 and EVAL-OOS-002. A PARTIAL score is not a pass.

The runner did not persist Gemini request or retry counters for this retest. This package does not invent those counts.

Derived public copies of the v0.7.0 responses are in [retest-v070-20261228T031330Z-03033b93-results.json](retest-v070-20261228T031330Z-03033b93-results.json).

An AI-assisted semantic review of this run is in `docs/16-V070-SEMANTIC-REVIEW.md`. Independent human review is recorded in `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md` as PASS=24. Automated scores remain PASS=2, PARTIAL=22, FAIL=0.
