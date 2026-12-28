# Meridian Assist
## Public Demonstration Preparation

**Document ID:** DOC-015  
**Version:** 0.7.0  
**Status:** Streamlit Community Cloud demonstration deployed  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This document records how the repository was prepared for a Streamlit Community Cloud demonstration. The original preparation pass did not deploy the application. A later Cloud launch of `app/main.py` failed with `ModuleNotFoundError: No module named 'core'`. After the import-path fix, the demonstration is deployed at [https://deepika-partha-meridian-assist-appmain-zmvpbh.streamlit.app/](https://deepika-partha-meridian-assist-appmain-zmvpbh.streamlit.app/).

## 2. Streamlit Community Cloud compatibility

- Deployed app: `https://deepika-partha-meridian-assist-appmain-zmvpbh.streamlit.app/`
- Application entry point: `app/main.py`
- Local command: `python -m streamlit run app/main.py`
- Community Cloud file path: `app/main.py`
- Import path: Streamlit executes `app/main.py` as a script and places `app/` on `sys.path`. The `core` package lives at the repository root. `app/main.py` therefore inserts `Path(__file__).resolve().parent.parent` on `sys.path` before importing `core`. The path is derived from the entrypoint file, not from a hardcoded local or Cloud directory.
- Observed Cloud error before that fix: `ModuleNotFoundError: No module named 'core'` at `from core.assistant import PolicyAssistant`.
- Regression coverage: `tests/test_ui.py::test_app_imports_core_when_launched_outside_repository_root` launches the app from a working directory outside the repository with the repository root removed from `sys.path`.
- Configuration file: `.streamlit/config.toml`
- Dependency file: `requirements.txt`, with versions pinned from the local working environment
- Local Python used for verification: `3.14.0`, recorded in `.python-version`
- Community Cloud Python version is selected in Advanced settings. The platform default is currently Python 3.12. Select Python 3.14 to match the local verification environment.
- Local credentials: `.env`
- Cloud credentials: Streamlit secrets, copied into unset environment variables by `apply_streamlit_secrets()`
- Example secrets file: `.streamlit/secrets.toml.example`
- Real secrets stay out of Git. `.env` and `.streamlit/secrets.toml` are ignored.

Pinned packages:

| Package | Version |
|---|---|
| streamlit | 1.69.0 |
| google-genai | 3.12.0 |
| scikit-learn | 1.10.0 |
| python-dotenv | 1.2.5 |
| pytest | 9.2.0 |

## 3. Public demo protections

The Streamlit interface now applies these configurable controls:

| Setting | Default | Purpose |
|---|---|---|
| `DEMO_MAX_GENERATION_REQUESTS` | 20 | Per-session limit on questions that would call the model |
| `DEMO_COOLDOWN_SECONDS` | 5 | Minimum wait between generated answers in one session |
| `DEMO_MAX_QUESTION_CHARS` | 500 | Rejects excessively long questions |

When a limit is reached, the interface shows a friendly message and does not display a raw exception. Questions that short-circuit before generation, such as out-of-scope refusals, remain available after the generation limit is reached.

These controls apply to one Streamlit browser session. They are not server-side authentication and they are not a global rate limit. A new session, another browser, or another client can start with a fresh allowance.

The application does not log user questions or credentials.

## 4. Recommended access control

The safest feasible approach without extra infrastructure is:

1. Keep the Community Cloud app private and invite named viewers. Private apps require viewer sign-in. A Community Cloud account can have one private app at a time.
2. Use a dedicated Gemini API key with a provider-side quota or budget cap, and revoke that key after the demonstration.
3. Keep the session limits as a courtesy control only.

If the demonstration must use a public URL, the provider-side quota is the remaining hard cap. Session limits will not stop multiple browsers or repeated sessions.

A shared in-app password would be weaker than Community Cloud viewer sign-in, because the password can be forwarded and the app would still be reachable.

## 5. Privacy disclosure

The interface states that:

- this is a fictional-company demonstration
- it is not a production-approved enterprise AI system
- users should not enter real confidential, client, financial, or personal information
- questions that require generation are sent to the configured external model provider
- answers are informational and may require human review

The interface does not claim that the external provider never retains submitted questions.

## 6. Evaluation evidence

Sanitized public evidence is in `evaluation/public/`. That package now includes derived copies of the baseline, v0.6.0 retest, and v0.7.0 retest responses. Original local run directories remain gitignored and unchanged. Automated scores in those copies are not human-review decisions.

## 7. Related documents

- [Deployment Readiness Audit](14-DEPLOYMENT-READINESS.md)
- [Operations Handoff](07-OPERATIONS-HANDOFF.md)
- [UI Design](10-UI-DESIGN.md)
- [Evaluation and Testing](06-EVALUATION-AND-TESTING.md)
