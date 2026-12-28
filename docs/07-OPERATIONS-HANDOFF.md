# Meridian Assist
## Operations Handoff

**Document ID:** DOC-007  
**Version:** 0.7.0  
**Status:** Local prototype handoff; v0.7.0 live retest recorded; Streamlit Community Cloud app deployed  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This document records the local operating procedure for the Meridian Assist prototype. It is not a production runbook.

## 2. Configuration

Copy `.env.example` to `.env` and set a real `GEMINI_API_KEY`. Do not commit `.env`.

| Setting | Current value |
|---|---|
| Model | `gemini-3.5-flash-lite` |
| Timeout | `30000` ms |
| Temperature | `0.1` |
| Max output tokens | `1024` |
| Session generation limit | `20` |
| Generation cooldown | `5` seconds |
| Maximum question length | `500` characters |

The code default, `.env.example`, and this handoff all use `gemini-3.5-flash-lite`. `gemini-2.5-flash` is retired for this prototype and is not the configured model.

Placeholder keys such as `your-gemini-api-key`, `replace_with_your_api_key`, and `xyz` are treated as missing.

## 3. Local execution

```bash
python -m pytest -v
python -m streamlit run app/main.py
```

The application entry point is `app/main.py`. Local verification used Python 3.14. Restart Streamlit after changing `.env`.

`app/main.py` inserts the repository root on `sys.path` from `__file__` before importing `core`. That bootstrap is required when Streamlit launches the script with `app/` on the import path, including Streamlit Community Cloud. Do not replace it with a hardcoded machine path.

For Community Cloud, set the entry point to `app/main.py`, select Python 3.14 in Advanced settings, and paste secrets from `.streamlit/secrets.toml.example` after replacing the placeholder key. Do not commit secrets. A Cloud launch previously failed with `ModuleNotFoundError: No module named 'core'`. After the import-path fix, the demonstration is deployed at the URL recorded in `README.md`.

## 4. Evaluation

Offline evaluation requires a mock-response file:

```bash
python scripts/evaluate.py --mock-responses path/to/mock_responses.json
```

The runner defaults to `tests/evaluation_cases_v2.json`. Pass `--dataset tests/evaluation_cases.json` only to reproduce original v1.0 scoring. Do not rescore the preserved baseline artifacts.

Live evaluation requires explicit authorization:

```bash
python scripts/evaluate.py --live --dataset tests/evaluation_cases_v2.json
```

Raw run artifacts are written to `evaluation/runs/<run_id>/` and are ignored by Git. A sanitized summary may be copied into `docs/` for submission after review. The AI-assisted semantic review of the first baseline is in `docs/08-BASELINE-SEMANTIC-REVIEW.md`. The v0.6.0 live retest is `evaluation/runs/20261228T025713Z-e86314e9/`. The v0.7.0 live retest is `evaluation/runs/20261228T031330Z-03033b93/`. The comparison is in `docs/12-LIVE-RETEST-COMPARISON.md`. The v0.7.0 AI-assisted semantic review is in `docs/16-V070-SEMANTIC-REVIEW.md`. Remaining work is listed in `docs/11-FUTURE-IMPROVEMENTS.md`.

The current evaluation runner does not persist Gemini request or retry counters. `evaluate_cases()` records the final response and any exception from `ask()`. It does not record generation attempts, validation retries, timeout, temperature, max output tokens, or retried API errors. A future counter must be added without rewriting historical run artifacts.

The v0.6.0 human-review worksheet is `docs/13-HUMAN-REVIEW-WORKSHEET.md`. All 24 cases there remain `NOT REVIEWED`. The v0.7.0 human-review worksheet is `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md`. All 24 cases there are recorded as `PASS`. Sanitized public copies of the live responses are in `evaluation/public/`. The deployment-readiness audit is `docs/14-DEPLOYMENT-READINESS.md`. The Streamlit Community Cloud demonstration is deployed at the URL recorded in `README.md`. Exact Gemini request counts for the v0.6.0 and v0.7.0 retests were not captured.

Travel-approval retrieval is covered by `tests/regression_travel_approval.json` and pytest. That set is separate from the 24-case evaluation datasets. A later live check of the exact question and two paraphrases is `evaluation/runs/20261228T061953Z-travel-approval/` locally, with a sanitized copy in `evaluation/public/travel-approval-live-check-20261228T061953Z.md`. Those results do not rescore the v0.7.0 24-case run.

## 5. Limitations

- The prototype uses fictional policies only.
- The first authorized live baseline is recorded under `evaluation/runs/20261228T024324Z-4c19f9aa/`. The v0.6.0 live retest is recorded under `evaluation/runs/20261228T025713Z-e86314e9/`. The v0.7.0 live retest is recorded under `evaluation/runs/20261228T031330Z-03033b93/`. The later travel-approval live check is `20261228T061953Z-travel-approval`. Later live runs need a new run ID and separate approval.
- The Streamlit Community Cloud demonstration is deployed at the URL recorded in `README.md`. See `docs/15-PUBLIC-DEMO.md`. Session limits remain per browser session and are not a provider-side quota.
- Session limits and cooldowns apply to one browser session. They do not prevent use across multiple sessions or clients.
- The safest feasible access control without extra infrastructure is a private Community Cloud app with invited viewers, plus a dedicated Gemini key with a provider-side quota.
- There is no named production owner for the Gemini key or quota. Local operation uses `.env`, which must not be committed. Cloud operation should use Streamlit secrets.
