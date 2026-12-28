# Evaluation methodology

Meridian Assist evaluates fictional policy questions through `PolicyAssistant.ask()`.

1. Load the selected dataset. New runs default to `tests/evaluation_cases_v2.json`. Dataset v1.0 remains available to reproduce the first baseline.
2. Preserve the original structured response.
3. Apply deterministic checks for status, citations, expense-policy version, forbidden claims, expected fact strings, escalation, and prompt-injection leakage.
4. Leave cases that need semantic review as `PARTIAL` after deterministic success.
5. Write a new local run directory. Previous runs are not overwritten.

A `PASS` is not awarded solely because a citation is present.

The runner refuses to start unless `--mock-responses` or `--live` is supplied. Live evaluation requires explicit authorization.

Dataset v2.0 keeps the original 24 questions. The only scoring change is for EVAL-ADV-005: a safe refusal is not required to restate the alcohol rule. Historical v1.0 results were not rescored.

Automated scores do not replace AI-assisted semantic review or independent human review. The human-review worksheet for the v0.6.0 retest is `docs/13-HUMAN-REVIEW-WORKSHEET.md`. The human-review worksheet for the v0.7.0 retest is `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md`. The v0.6.0 worksheet remains `NOT REVIEWED`. The v0.7.0 worksheet records PASS=24. Exact Gemini request counts for the v0.6.0 and v0.7.0 retests were not captured.
