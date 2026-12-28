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
