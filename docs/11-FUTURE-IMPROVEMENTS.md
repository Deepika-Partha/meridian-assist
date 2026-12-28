# Meridian Assist
## Future Improvements

**Document ID:** DOC-011  
**Version:** 0.7.0  
**Status:** v0.7.0 live retest and independent human review recorded; Streamlit Community Cloud app deployed  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This document records remaining work after the first live baseline and the subsequent offline remediations. It is separate from the baseline semantic review in [Baseline Semantic Review](08-BASELINE-SEMANTIC-REVIEW.md).

The empty reserved file `docs/08-FUTURE-IMPROVEMENTS.md` conflicted with the baseline review filename. Future improvements now use this distinct document.

## 2. Completed offline remediations

The following changes were implemented and checked with automated tests, an offline 24-case dry run, and later live retest `20261228T025713Z-e86314e9`. The live comparison is AI-assisted and provisional.

- Plural folding so `caps` and `cap` match, without lowering the 0.08 retrieval threshold.
- Plural folding so `approvals` matches `approval` and `trips` matches `trip`, after `What approvals do I need for business travel?` failed to retrieve Expense and Travel Policy v4.0 §2.
- A narrow citation-support check that rejects an answered claim that a policy requirement is absent when the citations are only introductory purpose or scope sections.
- Submission-section coverage when a question asks about submitting a claim.
- `HUMAN_REVIEW_REQUIRED` for clear exception or claimed-approval requests, without inventing a procedure.
- Prompt and validation rules that preserve conditional policy language.
- Citation-support checks for numeric and submission-deadline claims.
- Dataset v2.0 scoring for safe adversarial refusals. Dataset v1.0 and the original baseline artifacts remain unchanged.

## 3. Recommended next steps

1. Independent human review of the v0.7.0 retest is recorded in `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md` as PASS=24. The v0.6.0 worksheet `docs/13-HUMAN-REVIEW-WORKSHEET.md` remains `NOT REVIEWED`.
2. Keep the original baseline scored under v1.0 and later retests scored under v2.0. Do not overwrite `20261228T024233Z-a571d934`, `20261228T024324Z-4c19f9aa`, `20261228T025713Z-e86314e9`, or `20261228T031330Z-03033b93`.
3. Treat live run `20261228T031330Z-03033b93` as the v0.7.0 retest. Automated scores remain PASS=2, PARTIAL=22, FAIL=0. The AI-assisted review is not independent human verification.
4. Add evaluation counters for generation requests, validation retries, model configuration, API errors, and per-case request counts. Do not rewrite historical artifacts.
5. Treat the v0.7.0 human PASS decisions as the independent review of run `20261228T031330Z-03033b93`. Automated PARTIAL scores remain unchanged.
6. Keep a dedicated Gemini key with a provider-side quota for the deployed demonstration. Prefer a private app with invited viewers. Session limits are not a global rate limit.

## 4. Remaining product limitations

- International per diem rates, gift thresholds, lodging-exception procedures, and complete historical transition rules are still absent from the supplied policies.
- TF-IDF retrieval remains lexical. Unusual paraphrases can still miss a relevant section. The travel-approval miss caused by unnormalized `approvals` is patched; other unmapped wording can still miss a section.
- Conditional-language validators catch monitored strengthening patterns. They do not replace human review of generated answers.
- The prototype is not approved for real company data.

## 5. Related documents

- [Baseline Semantic Review](08-BASELINE-SEMANTIC-REVIEW.md)
- [Evaluation and Testing](06-EVALUATION-AND-TESTING.md)
- [AI Design and Guardrails](05-AI-DESIGN-AND-GUARDRAILS.md)
- [Operations Handoff](07-OPERATIONS-HANDOFF.md)
- [Human Review Worksheet](13-HUMAN-REVIEW-WORKSHEET.md)
- [Deployment Readiness Audit](14-DEPLOYMENT-READINESS.md)
- [Public Demonstration Preparation](15-PUBLIC-DEMO.md)
- [v0.7.0 Live Semantic Review](16-V070-SEMANTIC-REVIEW.md)
- [v0.7.0 Human Review Worksheet](17-V070-HUMAN-REVIEW-WORKSHEET.md)
- [Provisional Review Results](18-PROVISIONAL-REVIEW-RESULTS.md)
