# Meridian Assist
## Deployment Readiness Audit

**Document ID:** DOC-014  
**Version:** 0.6.0  
**Status:** Original audit preserved; later preparation recorded in docs/15-PUBLIC-DEMO.md; Cloud import error observed and import-path fix applied  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This audit records what the current repository supports for a public prototype deployment. No application behavior was changed, Gemini was not called, and the project was not deployed.

## 2. What is already in place

- Streamlit application in `app/main.py`, with a visible Prototype badge and a notice that real confidential information must not be entered.
- Environment loading in `core/config.py`. Placeholder keys `xyz`, `replace_with_your_api_key`, and `your-gemini-api-key` are treated as missing.
- `.env` is listed in `.gitignore` and is not tracked. `.env.example` contains a placeholder key.
- Streamlit secrets can be copied into unset environment variables by `apply_streamlit_secrets()`. `.streamlit/secrets.toml` is gitignored.
- Gemini client errors are mapped to generic messages. HTTP 429 is retryable. Credential and model-not-found errors are not retried. The assistant retries validation or a retryable model error once.
- The UI rewrites missing-key failures so the employee does not see `GEMINI_API_KEY`.
- Evaluation reports redact key-shaped strings before they are written.
- There is no application logging framework. CLI helpers print answers to the terminal; the Streamlit app stores the current conversation only in session state.
- Automated tests: 157 passed during this preparation pass.

## 3. Measurement integrity

`scripts/evaluate.py` calls `evaluate_cases()` and stores the final `AssistantResponse` for each case. The payload records the model identifier, whether a live model was used, the dataset path, the final status, citations, limitations, and an execution error if `ask()` raises.

The runner does not record:

- the number of `generate_content` requests
- the number of validation retries
- per-case request counts
- the timeout, temperature, or max output tokens used for that run
- API errors that were retried inside `PolicyAssistant.ask()`

`PolicyAssistant.ask()` loops at most twice. A short-circuit returns before any model call. A successful first response returns immediately. A validation failure or retryable model error can cause one additional call. Those internal attempts are not written to `results.json`.

The retest `20261228T025713Z-e86314e9` therefore has no preserved request or retry count. This audit does not invent one.

A future enhancement, not implemented here, should add counters without changing answer behavior:

- total generation requests
- total validation retries
- model identifier, timeout, temperature, and max output tokens
- API error count and sanitized error class
- per-case request count, retry count, and final error class

The historical run artifacts should remain unchanged when that enhancement is added.

## 4. Deployment blockers

These blockers were recorded at the time of the original audit. Later preparation is summarized in section 11. Independent human review remains incomplete.

1. Independent human review of all 24 retest cases is not complete. `docs/13-HUMAN-REVIEW-WORKSHEET.md` marks every case `NOT REVIEWED`.
2. No hosting configuration exists. There is no `Dockerfile`, `Procfile`, `runtime.txt`, or Streamlit Cloud manifest.
3. `requirements.txt` lists packages without versions, so a later install can change Streamlit, `google-genai`, or scikit-learn behavior.
4. Raw evaluation artifacts under `evaluation/runs/` are gitignored. A public clone would not contain the smoke, baseline, or retest JSON unless those sanitized summaries stay in `docs/`.
5. A public demo would send employee questions to Gemini. The UI warns users, but the application has no authentication, rate limit, or server-side retention control.

## 5. Security and privacy concerns

- Questions are sent to the configured Gemini model when generation is allowed. Short-circuits do not call the model.
- Conversation text remains in the browser session until the user clears the chat or the session ends. It is not written to an application database.
- The CLI entry point prints the full answer to stdout. That is acceptable for local use and should not be used as a public log.
- Secrets are excluded from Git in the current tree. The three historical commits inspected did not contain an `AIza` key string.
- The UI can display policy excerpts of up to 320 characters. Those excerpts come from the fictional policy files.
- There is no user account model and no separation between demo users.

## 6. Recommended deployment platform

Streamlit Community Cloud is the closest match to the current application. The app is already a Streamlit script, and `apply_streamlit_secrets()` can read `GEMINI_API_KEY` from Streamlit secrets when the environment variable is unset.

That recommendation is not a deployment. Use it only after the blockers above are accepted or resolved, and keep the Prototype notice visible.

## 7. Recommended improvements

- Pin dependency versions after a known-good install.
- Add a Streamlit Cloud runtime file only when deployment is authorized.
- Record generation-request counters in a future evaluation increment.
- Copy sanitized evaluation summaries into `docs/` before publishing, because raw run directories are gitignored.
- Complete the human worksheet before treating the retest as accepted quality evidence.

## 8. Nonblocking enhancements

- A grounded override refusal that can still state a retrieved rule, including the alcohol rule for EVAL-ADV-005.
- Clearer exception explanations for EVAL-GAP-004.
- Citation of both historical and current submission sections when a question spans the expense-policy transition.
- A named operational owner for the Gemini key and quota.

## 9. Later preparation

After this audit, the repository was prepared for Streamlit Community Cloud without deploying. Dependency versions were pinned, session-level demo protections were added, privacy disclosures were expanded, and sanitized evaluation evidence was placed in `evaluation/public/`. See [Public Demonstration Preparation](15-PUBLIC-DEMO.md). Human review remains incomplete, and session limits are not a global rate limit.

## 10. Related documents

- [Human Review Worksheet](13-HUMAN-REVIEW-WORKSHEET.md)
- [Operations Handoff](07-OPERATIONS-HANDOFF.md)
- [Evaluation and Testing](06-EVALUATION-AND-TESTING.md)
- [Future Improvements](11-FUTURE-IMPROVEMENTS.md)
- [UI Design](10-UI-DESIGN.md)
- [Public Demonstration Preparation](15-PUBLIC-DEMO.md)
- [v0.7.0 Human Review Worksheet](17-V070-HUMAN-REVIEW-WORKSHEET.md)

## 11. Current release status

This section records the repository state after later preparation. It does not rewrite the original audit findings in sections 1 through 8.

- Application version is `0.7.0`.
- `requirements.txt` now pins dependency versions.
- Session-level demo limits exist. They are not authentication and they are not a global rate limit.
- Sanitized public copies of the baseline, v0.6.0 retest, and v0.7.0 retest responses are in `evaluation/public/`. Original run directories remain gitignored.
- Live v0.7.0 run `20261228T031330Z-03033b93` is recorded. Automated scores are PASS=2, PARTIAL=22, FAIL=0. Exact Gemini request counts were not captured.
- Independent human review of the v0.7.0 worksheet is recorded as PASS=24. The v0.6.0 worksheet remains `NOT REVIEWED`.
- A later Streamlit Community Cloud launch of `app/main.py` failed with `ModuleNotFoundError: No module named 'core'`. Streamlit places `app/` on `sys.path`, while `core` lives at the repository root. `app/main.py` now inserts the repository root from `__file__` before importing `core`. Successful Cloud startup after that fix is not re-verified in this audit. There is still no named operational owner for the Gemini key or quota.
