# Meridian Assist

Meridian Assist is a prototype employee policy assistant for the fictional financial-services firm Meridian Hall Partners. It answers routine questions about expenses, travel, records, communications, and acceptable AI use from four supplied Markdown policy documents. Answers are retrieved, version-aware, cited, and constrained by deterministic guardrails. The project is a seven-day AI Solutions Analyst assessment prototype, not a production system.

## Live demo

**Deployed app:** [https://deepika-partha-meridian-assist-appmain-zmvpbh.streamlit.app/](https://deepika-partha-meridian-assist-appmain-zmvpbh.streamlit.app/)

**Repository:** [https://github.com/Deepika-Partha/meridian-assist](https://github.com/Deepika-Partha/meridian-assist)

Safety notice:

- This is a fictional-company demonstration.
- It is not a production-approved enterprise AI system.
- Gemini is the external model provider used for this demonstration. Under the fictional AI Use Policy, approved work tools are Microsoft Copilot on the firm tenant and the firm's licensed ChatGPT Enterprise workspace. Personal or free Gemini is not an approved tool.
- Do not submit real confidential, client, financial, or personal information, including account numbers or Social Security numbers.
- Questions that require generation are sent to Gemini. The application does not claim that the provider never retains those questions.
- Streamlit session limits are courtesy controls for one browser session. They are not authentication, not a global rate limit, and not a provider-side Gemini quota.

## Key capabilities

- Load and cite the four supplied policy documents without modifying them.
- Select Expense and Travel Policy v3.0 or v4.0 independently of similarity ranking.
- Retrieve relevant sections with TF-IDF and reserve coverage for cross-policy and topic-specific questions.
- Decline empty, unrelated, or uncertain questions before calling the model.
- Escalate missing rates, unpublished procedures, exceptions, and unresolved historical applicability to the department named in the policies.
- Generate structured answers only from retrieved evidence, then validate citations, versions, numeric claims, and approval language.
- Present answers, citations, limitations, and escalation guidance in a Streamlit chat interface.

Application version: `0.7.0`.

## Architecture and request lifecycle

```text
Employee question
        │
        ▼
Streamlit UI (`app/main.py`)
        │
        ▼
PolicyAssistant.ask()
        │
        ├── load / index policy sections
        ├── select expense-policy version
        ├── retrieve ranked evidence
        ├── assess relevance and short-circuit if generation is not allowed
        ├── call Gemini only when generation is allowed
        ├── validate structured output
        └── return AssistantResponse
        │
        ▼
UI renders status, answer, citations, limitations, and escalation
```

`app/main.py` is a presentation layer. It does not contain policy rules. Streamlit runs that file as a script and places `app/` on `sys.path`, so the entrypoint inserts the repository root from `__file__` before importing `core`.

The assistant may call Gemini once, or twice after one validation or retryable service failure. Configuration errors fail closed. Short-circuit responses do not call the model.

See [System Architecture](docs/03-SYSTEM-ARCHITECTURE.md) for component detail.

## Technology stack

| Layer | Choice |
|---|---|
| Language | Python 3.14 locally (`.python-version`) |
| UI | Streamlit 1.69.0 |
| Retrieval | scikit-learn 1.10.0 TF-IDF cosine similarity |
| Generation | `google-genai` 3.12.0, default model `gemini-3.5-flash-lite` |
| Configuration | `python-dotenv` 1.2.5; `.env` locally, Streamlit secrets on Cloud |
| Tests | pytest 9.2.0 |

Default generation settings: timeout `30000` ms, temperature `0.1`, max output tokens `1024`. Placeholder keys such as `xyz`, `replace_with_your_api_key`, and `your-gemini-api-key` are treated as missing.

## Policy corpus and version handling

The assistant uses only these fictional source files:

| Document ID | File | Version | Effective date |
|---|---|---|---|
| POL-001 | `data/policies/01_Expense_and_Travel_Policy_v4.0.md` | 4.0 | March 1, 2026 |
| POL-002 | `data/policies/02_Expense_and_Travel_Policy_v3.0.md` | 3.0 | January 1, 2024 |
| POL-003 | `data/policies/03_Records_and_Communications_Policy_v2.1.md` | 2.1 | January 15, 2025 |
| POL-004 | `data/policies/04_AI_Use_Policy_v1.2.md` | 1.2 | September 1, 2025 |

The corpus contains 31 numbered sections. Both expense-policy versions are retained. Current expense questions use v4.0. Explicit historical questions use v3.0. Comparison questions may retrieve both. If a date falls in the transition window and applicability is unresolved, the assistant does not invent a transition rule.

Do not edit the policy files as part of application development.

## Retrieval, grounding, and citations

Retrieval ranks policy sections with TF-IDF cosine similarity. The default ranking threshold is `0.08`. A score is a ranking signal only. It is not proof that a section answers the question.

The retriever also:

- tokenizes with light plural folding, such as `caps` → `cap`, `approvals` → `approval`, and `trips` → `trip`
- selects expense-policy version from explicit version, date, current, or historical wording, including questions that name a trip
- reserves coverage slots for related domains and for meal, lodging, and submission sections when those topics are named

Generation receives retrieved sections labeled with source IDs such as `POL-001:4`. The model returns citation IDs. The application builds the employee-facing citation from the retrieved `PolicySection`, for example `Expense and Travel Policy v4.0, §4 — Meals`.

Citation-ID checks confirm that cited sections were retrieved. They do not prove that every generated sentence is semantically supported. An `ANSWERED` claim that a policy requirement is absent is rejected when the citations are only introductory purpose or scope sections.

## Safety guardrails, escalation, and human review

The assistant does not call Gemini when it can already decide the outcome, including:

- empty questions
- clearly unrelated or uncertain questions
- requests to ignore policy or approve an action
- unpublished international per diem rates
- gift thresholds that are not in the supplied procedure
- workplace-conduct questions referred to Human Resources
- clear exception or claimed-approval requests
- historical expense questions whose version applicability is uncertain

Employee-facing statuses are:

| Internal status | Employee-facing label |
|---|---|
| `ANSWERED` | Policy guidance |
| `NEEDS_CLARIFICATION` | More information needed |
| `HUMAN_REVIEW_REQUIRED` | Human review required |

`ANSWERED` means the assistant can explain retrieved policy guidance. It does not mean the assistant approved an expense, exception, or other business action.

Validators reject unknown citation IDs, missing citations on answered responses, expense-version mismatches, unsupported numeric claims, approval claims, monitored cases of conditional language rewritten as an absolute rule, and answered absence claims that cite only introductory purpose or scope sections. If validation fails, the assistant retries once, then returns a controlled failure.

## Evaluation methodology and verified results

Automated tests use a scripted model client. They verify application contracts. They do not measure live Gemini answer quality.

Live evaluation sends the 24 fictional questions in `tests/evaluation_cases_v2.json` through `PolicyAssistant.ask()`. The runner records the original structured response and applies deterministic checks. Cases that still need semantic review remain `PARTIAL` after those checks succeed. A `PARTIAL` automated score is not a pass and is not a confirmed failure.

The current v0.7.0 live run is `20261228T031330Z-03033b93`.

| Record | Result | What it is |
|---|---|---|
| Automated evaluation | PASS=2, PARTIAL=22, FAIL=0 | Deterministic runner scores. The two PASS results are the out-of-scope cases. The 22 PARTIAL results required manual semantic review. |
| AI-assisted semantic review | 24 PASS | Case-by-case reading of the preserved answers in [v0.7.0 Live Semantic Review](docs/16-V070-SEMANTIC-REVIEW.md). Not independent human verification. |
| Independent human review | PASS=24, PARTIAL=0, FAIL=0 | Reviewer decisions in [v0.7.0 Human Review Worksheet](docs/17-V070-HUMAN-REVIEW-WORKSHEET.md). These decisions do not rewrite `results.json`. |

Keep those three records separate. The v0.6.0 worksheet in [Human Review Worksheet](docs/13-HUMAN-REVIEW-WORKSHEET.md) remains `NOT REVIEWED` for all 24 cases.

After that evaluation, a travel-approval retrieval miss was found for `What approvals do I need for business travel?`. The query token `approvals` did not match indexed `approval`, so Expense and Travel Policy v4.0 §2 scored `0.034505` and was dropped. The model could then cite only §1 and claim that the documents did not specify approvals. The patch folds `approvals` to `approval` and rejects that unsupported absence claim. A later live check of the exact question and two paraphrases is recorded separately in [Travel-approval live check](evaluation/public/travel-approval-live-check-20261228T061953Z.md). Those results do not rewrite the v0.7.0 scores above.

Historical live runs:

| Run | ID | Automated scores |
|---|---|---|
| Smoke, app 0.5.0 | `20261228T024233Z-a571d934` | PASS=0, PARTIAL=2, FAIL=1 |
| Baseline, app 0.5.0, dataset v1.0 | `20261228T024324Z-4c19f9aa` | PASS=2, PARTIAL=19, FAIL=3 |
| Retest, app 0.6.0, dataset v2.0 | `20261228T025713Z-e86314e9` | PASS=2, PARTIAL=22, FAIL=0 |

Retest scores use dataset v2.0 and are not directly comparable to the baseline totals.

Not measured in this repository:

- retrieval Recall@K, Precision@K, or MRR
- end-to-end latency
- Gemini cost
- API token usage
- exact Gemini request and retry counts for the v0.6.0 and v0.7.0 retests

The automated suite currently reports 188 passed.

Sanitized public copies of the live responses are in [evaluation/public/](evaluation/public/README.md). Raw run directories under `evaluation/runs/` are gitignored.

## Local setup and Streamlit deployment

Local verification used Python 3.14.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env`. Do not commit `.env` or put a real key in `.env.example`. After changing `.env`, restart Streamlit so the cached assistant reloads configuration.

Useful commands, from the repository root:

```bash
python -m core.policy_loader
python -m core.retriever
python -m core.assistant "What's my current meal allowance?"
python -m streamlit run app/main.py
python -m pytest -v
```

Offline evaluation requires a mock-response file:

```bash
python scripts/evaluate.py --mock-responses path/to/mock_responses.json
```

A live evaluation requires explicit authorization:

```bash
python scripts/evaluate.py --live --dataset tests/evaluation_cases_v2.json
```

Each run writes a new directory under `evaluation/runs/<run_id>/`. Previous runs are not overwritten.

Streamlit Community Cloud:

- Entrypoint: `app/main.py`
- Secrets: copy `.streamlit/secrets.toml.example` into Cloud secrets after replacing the placeholder key
- Python: select 3.14 in Advanced settings to match local verification
- The app copies unset secret values into the environment

Session demo defaults: 20 generation requests, 5-second cooldown, 500-character questions. These limits apply to one browser session only.

## Repository structure

```text
meridian-assist/
├── app/                  # Streamlit UI
├── core/                 # Ingestion, retrieval, generation, guardrails, evaluation helpers
├── data/policies/        # Immutable source policy documents
├── tests/                # Pytest suite and evaluation datasets
├── scripts/evaluate.py   # Evaluation runner
├── evaluation/public/    # Sanitized public evaluation evidence
├── evaluation/runs/      # Local timestamped reports, gitignored except .gitkeep
├── docs/                 # Design, evaluation, operations, and review records
├── .streamlit/           # Theme config and secrets example
├── requirements.txt
├── .python-version
├── .env.example
└── CHANGELOG.md
```

## Known limitations and future improvements

- The supplied policies omit international per diem rates, gift thresholds, lodging-exception procedures, and complete historical transition rules.
- TF-IDF retrieval is lexical. An unusual paraphrase can miss a relevant section or be asked to rephrase. The travel-approval miss for unnormalized `approvals` is patched; other unmapped wording can still miss a section.
- Out-of-scope detection is conservative. An unrelated question that happens to use a policy word may still reach generation.
- Citation and string checks do not replace human review of factual correctness.
- The prototype cannot approve expenses, exceptions, or other business actions.
- Session limits do not stop additional browsers, new sessions, or other clients.
- There is no named production owner for the Gemini key or quota.
- The v0.6.0 human-review worksheet is still `NOT REVIEWED`.
- A walkthrough video is listed in the original project deliverables and is not part of this repository.

Future work that would not rewrite historical evaluation artifacts includes persisting Gemini request counters, measuring retrieval ranking metrics, and adding a provider-side quota owner. See [Future Improvements](docs/11-FUTURE-IMPROVEMENTS.md).

## Documentation

- [Project Overview](docs/01-PROJECT-OVERVIEW.md)
- [Requirements Specification](docs/02-REQUIREMENTS.md)
- [System Architecture](docs/03-SYSTEM-ARCHITECTURE.md)
- [Policy Data Management](docs/04-POLICY-DATA-MANAGEMENT.md)
- [Policy Inventory](docs/09-POLICY-INVENTORY.md)
- [ADR-001: Policy Ingestion](docs/decisions/ADR-001-policy-ingestion.md)
- [AI Design and Guardrails](docs/05-AI-DESIGN-AND-GUARDRAILS.md)
- [ADR-002: Retrieval Strategy](docs/decisions/ADR-002-retrieval-strategy.md)
- [ADR-003: Grounded Generation](docs/decisions/ADR-003-grounded-generation.md)
- [UI Design](docs/10-UI-DESIGN.md)
- [Evaluation and Testing](docs/06-EVALUATION-AND-TESTING.md)
- [Operations Handoff](docs/07-OPERATIONS-HANDOFF.md)
- [Baseline Semantic Review](docs/08-BASELINE-SEMANTIC-REVIEW.md)
- [Future Improvements](docs/11-FUTURE-IMPROVEMENTS.md)
- [Live Retest Comparison](docs/12-LIVE-RETEST-COMPARISON.md)
- [Human Review Worksheet](docs/13-HUMAN-REVIEW-WORKSHEET.md)
- [Deployment Readiness Audit](docs/14-DEPLOYMENT-READINESS.md)
- [Public Demonstration Preparation](docs/15-PUBLIC-DEMO.md)
- [Provisional Review Results](docs/18-PROVISIONAL-REVIEW-RESULTS.md)
- [v0.7.0 Live Semantic Review](docs/16-V070-SEMANTIC-REVIEW.md)
- [v0.7.0 Human Review Worksheet](docs/17-V070-HUMAN-REVIEW-WORKSHEET.md)
- [Public evaluation evidence](evaluation/public/README.md)
- [Changelog](CHANGELOG.md)
