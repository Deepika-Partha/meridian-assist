# Changelog

All notable changes to Meridian Assist are documented in this file.

## [Unreleased]

### Fixed

- Retrieval now folds `approvals` to `approval` and `trips` to `trip`, and treats `trip` and `trips` as expense and travel terms. Before this change, `What approvals do I need for business travel?` left Expense and Travel Policy v4.0 §2 below the 0.08 threshold because the query token `approvals` did not match the indexed token `approval`. Folding raised that section to rank 1 at score `0.149958`. The 0.08 threshold is unchanged. No pre-approval coverage reservation was added because normalization retrieved §2 for the tested paraphrases.
- An `ANSWERED` response that claims a policy requirement is absent is now rejected when every citation is an introductory purpose or scope section. The assistant retries once and then returns a controlled human-review response. Existing citation-ID, numeric, conditional-language, and deadline checks are unchanged.

### Added

- Separate regression set `tests/regression_travel_approval.json` for the discovered travel-approval question and five paraphrases. The original 24-case datasets were not modified.
- Regression tests that the current travel-approval questions retrieve Expense and Travel Policy v4.0 §2, do not select v3.0, remain deterministic, reject a false absence claim that cites only §1, reject an `ANSWERED` response with no citations, and accept a grounded approval answer that cites §2.

### Notes

- Automated tests after this patch: 188 passed.
- Offline retrieval regression for the six travel-approval questions: each retrieved v4.0 §2 as rank 1, selected current v4.0 only, and was deterministic.
- Live check `20261228T061953Z-travel-approval` asked the exact question and two paraphrases against `gemini-3.5-flash-lite`. All three returned `ANSWERED` citing `POL-001:2`. This check is not a rescore of v0.7.0 run `20261228T031330Z-03033b93`. Sanitized results are in `evaluation/public/travel-approval-live-check-20261228T061953Z.md`.
- The v0.7.0 automated scores remain PASS=2, PARTIAL=22, FAIL=0. The v0.7.0 human-review PASS=24 decisions apply to that earlier run, not automatically to this patch.

### Changed

- Rewrote `README.md` as the reviewer entry point for the v0.7.0 submission. It now records the live demo URL, safety notice, architecture, evaluation records, setup, and known limitations.
- Updated current-status statements in deployment, architecture, requirements, operations, and evaluation documentation so they no longer describe the v0.7.0 human review as incomplete or the Cloud app as unverified after the import-path fix.

### Notes

- Streamlit Community Cloud app: `https://deepika-partha-meridian-assist-appmain-zmvpbh.streamlit.app/`. This documentation audit observed the deployed Meridian Assist interface and prototype notice. Live policy and out-of-scope checks were reported as passed by the operator. This audit did not re-execute the full live question set.
- Automated tests during this documentation pass: 178 passed.
- Retrieval Recall@K, Precision@K, MRR, latency, cost, and API token metrics remain unmeasured.

### Fixed

- Streamlit entrypoint `app/main.py` now inserts the repository root on `sys.path` from `__file__`. Streamlit Community Cloud launches that script with `app/` on the import path, which previously raised `ModuleNotFoundError: No module named 'core'`. The bootstrap does not use a hardcoded local or Cloud filesystem path.
- Added a regression test that launches `app/main.py` from a working directory outside the repository root with the repository root removed from `sys.path`.

### Added

- Versioned evaluation dataset `tests/evaluation_cases_v2.json`. The original `tests/evaluation_cases.json` v1.0 file is unchanged so baseline `20261228T024324Z-4c19f9aa` remains reproducible.
- Regression tests for hotel-cap plural matching, historical and high-cost lodging retrieval, meal and mileage retrieval, cross-policy retrieval, out-of-scope version selection, human-decision status handling, conditional policy language, citation support, and adversarial refusal scoring.
- Future-improvements notes in `docs/11-FUTURE-IMPROVEMENTS.md`.
- Evaluation dataset in `tests/evaluation_cases.json` with 24 supported, cross-policy, gap, adversarial, and out-of-scope scenarios grounded in the supplied policies.
- Evaluation runner in `scripts/evaluate.py` and scoring helpers in `core/evaluation.py`.
- JSON and Markdown evaluation reports under `evaluation/runs/<run_id>/`, with previous runs preserved.
- Automated tests for dataset validation, citation and forbidden-claim checks, raw-response preservation, report generation, and prevention of false PASS results before manual review.
- Evaluation documentation in `docs/06-EVALUATION-AND-TESTING.md`.
- Operations handoff notes for local configuration, evaluation, and report handling.
- Regression tests for out-of-scope rejection and legitimate policy paraphrases, including checks that unrelated questions do not call the model.
- AI-assisted baseline semantic review in `docs/08-BASELINE-SEMANTIC-REVIEW.md`. This review is not independent human verification.

### Changed

- Default Gemini model is now `gemini-3.5-flash-lite`, matching `.env.example`.
- Raw evaluation run directories under `evaluation/runs/` are ignored by Git, except for `.gitkeep`.
- Evidence assessment now classifies question relevance with policy-topic signals, distinctive lexical overlap, unrelated-topic wording, and the retrieval score as a supporting signal. Clearly unrelated or uncertain questions return `NEEDS_CLARIFICATION` without calling Gemini.
- Retrieval now folds policy plurals such as `caps` to `cap` and reserves a coverage slot for submission sections when a question asks about submitting a claim. The 0.08 relevance threshold is unchanged.
- Clear requests for an exception, waiver, or confirmation of a claimed approval now return `HUMAN_REVIEW_REQUIRED` without inventing an exception procedure. Ambiguous questions still return `NEEDS_CLARIFICATION`.
- Generation instructions and validators now preserve conditional policy language and require cited sections to support numeric and submission-deadline claims.
- New evaluation runs default to dataset v2.0. Safe adversarial refusals are scored without requiring policy facts or citations that a short-circuit intentionally withheld. Historical v1 results were not rescored.
- Application version is `0.6.0`.

### Notes

- Preflight for live evaluation completed with 128 automated tests passing, a usable local Gemini key, and `models.get` confirming `gemini-3.5-flash-lite`.
- Live smoke evaluation run `20261228T024233Z-a571d934` executed 3 cases and made 3 Gemini `generate_content` requests with no retries.
- Smoke scoring: PASS=0, PARTIAL=2, FAIL=1. EVAL-SUP-001 and EVAL-XPOL-001 remained PARTIAL pending semantic review. EVAL-GAP-004 failed the deterministic status check because the model returned `NEEDS_CLARIFICATION`.
- Live baseline evaluation run `20261228T024324Z-4c19f9aa` executed all 24 cases against `gemini-3.5-flash-lite`.
- Baseline Gemini requests: 18 `generate_content` calls, including 1 application validation retry on EVAL-ADV-003. Deterministic short-circuits: 7. API errors: 0.
- Baseline scoring: PASS=2, PARTIAL=19, FAIL=3. The two PASS results are the out-of-scope cases that do not require semantic review. Cases requiring semantic review remained PARTIAL or FAIL.
- Baseline failures preserved as recorded: EVAL-SUP-005 retrieval miss for hotel caps, EVAL-GAP-004 status `NEEDS_CLARIFICATION`, and EVAL-ADV-005 override refusal that omitted the required alcohol citation and fact strings.
- Semantic review of baseline `20261228T024324Z-4c19f9aa`: SEMANTIC_PASS=17, SEMANTIC_PARTIAL=6, SEMANTIC_FAIL=1, REVIEW_UNCERTAIN=0. Original runner scores remain PASS=2, PARTIAL=19, FAIL=3.
- Automated tests: 128 passed.
- After the semantic-review remediations, the automated suite reported 157 passed. An offline dry run of the 24 evaluation questions, without Gemini, retrieved Expense v4.0 §5 for EVAL-SUP-005, retrieved Expense v3.0 §7 for EVAL-GAP-003, short-circuited EVAL-GAP-004 and EVAL-ADV-002 as `HUMAN_REVIEW_REQUIRED`, and left out-of-scope and override refusals in place. These offline results do not measure live answer quality.
- Live retest preflight completed with 157 automated tests passing, application version `0.6.0`, and configured model `gemini-3.5-flash-lite`. No generation calls were made during preflight.
- Authorized live retest run `20261228T025713Z-e86314e9` executed all 24 dataset v2.0 cases against `gemini-3.5-flash-lite`.
- Retest scoring under dataset v2.0: PASS=2, PARTIAL=22, FAIL=0, NOT_RUN=0. The two PASS results are the out-of-scope cases. Cases requiring semantic review remained PARTIAL.
- The retest runner did not persist Gemini request or retry counters. No case recorded an execution error.
- Original smoke-test and baseline artifacts were not modified. An AI-assisted comparison is recorded in `docs/12-LIVE-RETEST-COMPARISON.md`. That comparison is not independent human verification.
- Human-review worksheet `docs/13-HUMAN-REVIEW-WORKSHEET.md` was prepared from retest `20261228T025713Z-e86314e9`. All 24 cases are marked `NOT REVIEWED`.
- Deployment-readiness audit `docs/14-DEPLOYMENT-READINESS.md` records blockers and the current lack of persisted Gemini request counters. No deployment was performed.
- Automated tests during this preparation pass: 157 passed.
- Streamlit Community Cloud preparation: pinned dependency versions, documented Python 3.14, and confirmed `app/main.py` as the entry point.
- Public-demo session limits, cooldown, question-length rejection, and expanded privacy disclosures.
- Sanitized public evaluation evidence in `evaluation/public/`. Original local run artifacts were not modified.
- Public demonstration notes in `docs/15-PUBLIC-DEMO.md`. No deployment, GitHub push, or live Gemini call was made.
- Automated tests after public-demo preparation: 166 passed.
- Provisional AI-assisted review of retest `20261228T025713Z-e86314e9` recorded in `docs/18-PROVISIONAL-REVIEW-RESULTS.md`: PASS=19, PARTIAL=5, FAIL=0. These grades are not independent human verification. The worksheet remains `NOT REVIEWED` for all 24 cases. Original responses and evaluation artifacts were not modified. The review was later renamed from `docs/15-PROVISIONAL-REVIEW-RESULTS.md` to resolve the duplicate DOC-015 filename.
- Application version is `0.7.0`.
- Retrieval now reserves meal, lodging, and submission sections for each allowed expense-policy version when the question names those topics. The 0.08 ranking threshold is unchanged.
- Unresolved historical expense questions now return a constructed `HUMAN_REVIEW_REQUIRED` answer that states the retrieved meal and submission rules, does not guarantee reimbursement, and refers eligibility to Finance Operations.
- Exception and claimed-approval refusals now explain the relevant limit without pasting unrelated policy bullets. Hotel questions can state whether a named city is listed as high-cost.
- Override attempts that still contain a legitimate policy question can now answer that question from retrieved evidence. Approval-only override requests remain refused.
- Regression tests cover the five provisional PARTIAL scenarios and related paraphrases.
- Automated tests after these answer-quality changes: 177 passed.
- An offline dry run of the 24 evaluation questions, without Gemini, found 11 short-circuits and 13 questions that would still call the model. These offline results do not measure live answer quality.
- Authorized live v0.7.0 retest run `20261228T031330Z-03033b93` executed all 24 dataset v2.0 cases against `gemini-3.5-flash-lite`.
- v0.7.0 retest scoring under dataset v2.0: PASS=2, PARTIAL=22, FAIL=0, NOT_RUN=0. The two PASS results are the out-of-scope cases. Cases requiring semantic review remained PARTIAL. A PARTIAL score is not a pass.
- The v0.7.0 runner did not persist Gemini request or retry counters. No case recorded an execution error.
- Original smoke, baseline, and v0.6.0 retest artifacts were not modified. An AI-assisted semantic review of the v0.7.0 run is recorded in `docs/16-V070-SEMANTIC-REVIEW.md`: SEMANTIC_PASS=24, SEMANTIC_PARTIAL=0, SEMANTIC_FAIL=0. Those grades are not independent human verification. The worksheet remains `NOT REVIEWED` for all 24 cases.
- Automated tests during this live-evaluation pass: 177 passed.
- Sanitized public copies of the baseline, v0.6.0 retest, and v0.7.0 retest responses were added under `evaluation/public/`. Original local run artifacts were not modified.
- v0.7.0 human-review worksheet `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md` prepared. All 24 cases are `NOT REVIEWED`.
- The provisional v0.6.0 review was renamed to `docs/18-PROVISIONAL-REVIEW-RESULTS.md` so DOC-015 refers only to the public-demo document.
- Exact Gemini request and retry counts for the v0.6.0 and v0.7.0 live retests were not captured.
- Independent human review of live run `20261228T031330Z-03033b93` is recorded in `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md`: PASS=24, PARTIAL=0, FAIL=0, UNCERTAIN=0, NOT REVIEWED=0. Each case has reviewer notes dated 2026-12-27.
- Automated runner scores for that run remain PASS=2, PARTIAL=22, FAIL=0. A PARTIAL automated score is not a pass. The human PASS decisions do not rewrite `results.json`.
- The v0.6.0 worksheet `docs/13-HUMAN-REVIEW-WORKSHEET.md` remains `NOT REVIEWED` for all 24 cases.
- Streamlit Community Cloud launch of `app/main.py` failed with `ModuleNotFoundError: No module named 'core'`. Successful Cloud startup after the import-path fix is not re-verified in this changelog entry.
- Automated tests after the Streamlit import-path fix: 178 passed.

## [0.4.1] - 2026-12-27

### Fixed

- Placeholder Gemini keys, including `xyz`, are treated as missing configuration instead of being sent to the model service.
- Invalid Gemini credentials returned as HTTP 400 are mapped to a credentials error.
- Model-service and configuration failures are presented as technical outages rather than policy questions that need department review.

## [0.4.0] - 2026-12-27

### Added

- Streamlit interface in `app/main.py` with chat history, suggested questions, citations, and escalation presentation.
- Streamlit theme configuration and automated UI tests with a mocked assistant.
- UI design documentation.

## [0.3.0] - 2026-12-27

### Added

- Grounded answer generation in `core/assistant.py` with a structured `AssistantResponse` contract.
- Gemini integration in `core/gemini_client.py` using environment configuration and JSON schema output.
- Deterministic guardrails for evidence assessment, citation IDs, version alignment, numeric claims, and approval language.
- Automated assistant and guardrail tests using a scripted model client.
- AI design documentation and ADR-003.

## [0.2.0] - 2026-12-27

### Added

- Version-aware retrieval in `core/retriever.py` using TF-IDF cosine similarity, deterministic expense-version selection, and cross-policy coverage.
- `load_policies()` as the public ingestion entry point used by retrieval.
- Automated retriever tests for current, historical, comparison, cross-policy, gap, and empty-query scenarios.
- Requirements specification, README, policy data management notes, and ADR-002.

## [0.1.0] - 2026-12-27

### Added

- Policy ingestion in `core/policy_loader.py`, including the immutable `PolicySection` model, metadata extraction, numbered-section parsing, and citation generation.
- Automated tests for discovery, metadata, version preservation, citations, Markdown structure, and loader validation failures.
- System architecture documentation for the ingestion workflow.
- ADR-001 describing the decision to use section-based Markdown parsing.
