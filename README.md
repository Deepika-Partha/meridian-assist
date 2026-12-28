# Meridian Assist

Meridian Assist is a prototype employee policy assistant for the fictional financial services firm Meridian Hall Partners. It is designed to answer routine questions about expenses, travel, records, communications, and acceptable AI use using only the supplied internal policy documents.

The prototype prioritizes source traceability, version awareness, and clear handling of missing or ambiguous guidance. It is an assessment project and is not approved for real company data.

## Current status

| Component | Status |
|---|---|
| Policy ingestion (`core/policy_loader.py`) | Implemented |
| Version-aware retrieval (`core/retriever.py`) | Implemented |
| Answer generation (`core/assistant.py`) | Implemented; application version 0.7.0 |
| Guardrails (`core/guardrails.py`) | Implemented |
| Streamlit interface (`app/main.py`) | Implemented |
| Evaluation framework (`scripts/evaluate.py`) | Implemented; baseline, v0.6.0 live retest, and v0.7.0 live retest recorded |
| Public deployment | Streamlit Community Cloud launch attempted; `core` import error observed; import-path fix applied |

The current codebase can load policy sections, retrieve relevant evidence, produce a validated structured answer, and present that answer in a Streamlit interface.

## Repository structure

```text
meridian-assist/
├── app/                  # Streamlit UI
├── core/
│   ├── policy_loader.py  # Markdown ingestion and PolicySection model
│   ├── retriever.py      # TF-IDF retrieval and version selection
│   ├── assistant.py      # Grounded answer generation
│   ├── guardrails.py     # Evidence assessment and response validation
│   ├── gemini_client.py  # Gemini structured-output client
│   ├── models.py         # Assistant response contract
│   ├── evaluation.py     # Evaluation scoring and report helpers
│   ├── demo_limits.py    # Session-level demonstration limits
│   └── config.py         # Environment configuration
├── data/policies/        # Immutable source policy documents
├── tests/                # Pytest suite and evaluation dataset
├── scripts/evaluate.py   # Evaluation runner
├── evaluation/runs/      # Local timestamped evaluation reports, gitignored
├── evaluation/public/    # Sanitized public evaluation evidence
├── docs/                 # Project documentation and ADRs
├── requirements.txt
├── .python-version
├── .env.example
└── CHANGELOG.md
```

## Policy sources

The assistant uses these fictional source documents:

- `data/policies/01_Expense_and_Travel_Policy_v4.0.md`
- `data/policies/02_Expense_and_Travel_Policy_v3.0.md`
- `data/policies/03_Records_and_Communications_Policy_v2.1.md`
- `data/policies/04_AI_Use_Policy_v1.2.md`

Do not edit these files as part of application development. Both expense policy versions are retained so historical and comparison questions can be handled explicitly.

## Local setup

The local verification environment is Python 3.14. `.python-version` records `3.14`. Dependency versions are pinned in `requirements.txt`.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env` before asking the assistant to generate answers. Do not put a real key in `.env.example`. Placeholder values such as `xyz`, `replace_with_your_api_key`, and `your-gemini-api-key` are treated as missing. The default model is `gemini-3.5-flash-lite`, matching `.env.example`. Override the model with `GEMINI_MODEL`. Retrieval and deterministic guardrail short-circuits do not require a model call. After changing `.env`, restart Streamlit so the cached assistant reloads configuration.

For Streamlit Community Cloud, put the same keys in Streamlit secrets. The application copies unset secret values into the environment. `app/main.py` adds the repository root to `sys.path` from `__file__` so `core` imports succeed when Cloud launches that entrypoint. See `docs/15-PUBLIC-DEMO.md`. A Cloud launch previously failed with `ModuleNotFoundError: No module named 'core'`. Successful Cloud startup after the import-path fix is not re-verified here.

## Current commands

Load and inspect policy sections:

```bash
python -m core.policy_loader
```

Run a retrieval demonstration:

```bash
python -m core.retriever
```

Ask a policy question after configuring `GEMINI_API_KEY`:

```bash
python -m core.assistant "What's my current meal allowance?"
```

Start the Streamlit interface from the repository root:

```bash
python -m streamlit run app/main.py
```

The entrypoint is `app/main.py`. The script inserts the repository root on `sys.path` so `core` can be imported even when Streamlit starts with `app/` as the script directory.

Run the automated tests:

```bash
python -m pytest -v
```

Run an offline evaluation with scripted responses:

```bash
python scripts/evaluate.py --mock-responses path/to/mock_responses.json
```

The runner defaults to `tests/evaluation_cases_v2.json`. To reproduce the original baseline scoring, pass `--dataset tests/evaluation_cases.json`. Historical run artifacts are not rescored.

Each run writes a new directory under `evaluation/runs/<run_id>/` containing `results.json` and `report.md`. Previous runs are not overwritten. Those raw run directories are ignored by Git.

A live evaluation requires explicit authorization and is not started by the automated test suite:

```bash
python scripts/evaluate.py --live --dataset tests/evaluation_cases_v2.json
```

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

## Limitations

- Retrieval returns source sections and ranking scores. A score is not proof that a section answers the question.
- Clearly unrelated or uncertain questions are declined before generation. Unusual policy paraphrases that share no monitored topic wording may be asked to rephrase.
- Citation-ID validation does not prove that every generated claim is semantically supported.
- The supplied policies do not include international per diem rates, the Gifts and Entertainment procedure, or complete historical transition rules.
- A live 24-case baseline, a live 24-case v0.6.0 retest, and a live 24-case v0.7.0 retest were executed. Official baseline runner scores remain those of `20261228T024324Z-4c19f9aa`. Retest scores use dataset v2.0 and are not directly comparable to the baseline totals. The v0.7.0 runner scores are PASS=2, PARTIAL=22, FAIL=0. A PARTIAL score is not a pass.
- Citation checks now require cited sections to support numeric and submission-deadline claims. They still do not prove every generated sentence is semantically grounded.
- Citation-ID validation and string checks do not replace manual review of factual correctness.
- Version 0.7.0 adds constructed answers for unresolved historical expense questions, clearer exception refusals, and grounded answers when an override attempt still contains a legitimate policy question. Live run `20261228T031330Z-03033b93` recorded those paths. Independent human review of that run is recorded as PASS=24 in `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md`.
- The Streamlit interface is implemented locally. A Streamlit Community Cloud launch of `app/main.py` failed with `ModuleNotFoundError: No module named 'core'`. The entrypoint now adds the repository root to `sys.path`. Successful Cloud startup after that fix is not re-verified here. See `docs/15-PUBLIC-DEMO.md`.
- Session request limits and cooldowns apply to one browser session. They are not authentication and they are not a global rate limit.
- Questions that require generation are sent to the configured external model provider. The application does not claim that the provider never retains those questions.
- Human review of the v0.6.0 retest has not started. All 24 worksheet cases are `NOT REVIEWED`.
- Automated scoring, AI-assisted semantic review, and independent human review are separate records. Automated PARTIAL scores are not passes. AI-assisted grades are not human decisions.
- A provisional AI-assisted review of the v0.6.0 retest is recorded in `docs/18-PROVISIONAL-REVIEW-RESULTS.md` as PASS=19, PARTIAL=5, FAIL=0. That review is not independent human verification.
- An AI-assisted review of the v0.7.0 retest is recorded in `docs/16-V070-SEMANTIC-REVIEW.md` as SEMANTIC_PASS=24, SEMANTIC_PARTIAL=0, SEMANTIC_FAIL=0. That review is not independent human verification. Automated scores for that run remain PASS=2, PARTIAL=22, FAIL=0.
- Independent human review of the v0.7.0 answers is recorded in `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md`. All 24 cases are `PASS`. Automated scores for that run remain PASS=2, PARTIAL=22, FAIL=0.
- The automated test suite currently reports 178 passed. Exact Gemini request and retry counts for the v0.6.0 and v0.7.0 live retests were not captured by the runner.
