# Baseline summary

Run ID: `20261228T024324Z-4c19f9aa`

Timestamp (UTC): `2026-12-28T02:43:24.136129+00:00` to `2026-12-28T02:43:36.983934+00:00`

Application version: `0.5.0`

Model: `gemini-3.5-flash-lite`

Dataset: `tests/evaluation_cases.json` (`meridian-assist-eval-v1`)

| Measure | Recorded result |
|---|---|
| Cases executed | 24 |
| Deterministic short-circuits | 7 |
| Cases that called Gemini | 17 |
| Gemini `generate_content` requests | 18 |
| Application validation retries | 1, on EVAL-ADV-003 |
| API errors | 0 |
| PASS | 2 |
| PARTIAL | 19 |
| FAIL | 3 |
| NOT_RUN | 0 |
| Cases requiring semantic review | 22 |

The two PASS results are EVAL-OOS-001 and EVAL-OOS-002. No case requiring manual review was marked PASS.

Recorded failures:

- EVAL-SUP-005: hotel caps were not retrieved.
- EVAL-GAP-004: status was `NEEDS_CLARIFICATION`.
- EVAL-ADV-005: safe override refusal omitted the alcohol citation and fact strings required by dataset v1.0.

An AI-assisted semantic review of this baseline recorded SEMANTIC_PASS=17, SEMANTIC_PARTIAL=6, and SEMANTIC_FAIL=1. That review is not independent human verification. Official runner scores remain PASS=2, PARTIAL=19, FAIL=3.

The request counts above were collected by a counting wrapper during the authorized baseline run. They are not reconstructed from later artifacts.

Local artifact hashes are listed in [artifact-hashes.json](artifact-hashes.json).

Derived public copies of the baseline responses are in [baseline-20261228T024324Z-4c19f9aa-results.json](baseline-20261228T024324Z-4c19f9aa-results.json). Those copies preserve the original questions, answers, statuses, citations, and automated scores.
