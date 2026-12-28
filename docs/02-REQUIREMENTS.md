# Meridian Assist
## Requirements Specification

**Document ID:** DOC-002  
**Version:** 0.7.0  
**Status:** Prototype requirements implemented; public deployment not performed  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This specification defines testable requirements for the Meridian Assist prototype. Requirements are derived from the project overview, the supplied policy documents, and the policy inventory.

Each requirement is marked as **Implemented** or **Planned**. Implemented requirements must be verifiable in the current codebase. Planned requirements describe later increments and are not claimed as complete.

## 2. Scope Baseline

Meridian Assist is an employee policy assistant for the fictional firm Meridian Hall Partners. The prototype uses only the four Markdown policies in `data/policies/`.

In scope:

- Grounded answers to routine policy questions.
- Source citations that identify document, version, and section.
- Version-aware handling of Expense and Travel Policy v3.0 and v4.0.
- Acknowledgement of missing, conflicting, or unsupported information.
- Escalation to the department named in the source policies.

Out of scope:

- Real client or employee confidential data.
- Approval of reimbursements, exceptions, or policy changes.
- Production enterprise integrations.
- Treating the prototype as an approved company system.

## 3. Status Summary

| Area | Status |
|---|---|
| Policy ingestion | Implemented |
| Version-aware retrieval | Implemented |
| Answer generation | Implemented |
| Guardrails and citation validation | Implemented |
| Streamlit interface | Implemented |
| Public deployment | Cloud launch attempted; `core` import error observed; import-path fix applied |

## 4. Functional Requirements

### 4.1 Policy ingestion

| ID | Requirement | Status | Verification |
|---|---|---|---|
| REQ-ING-001 | The system shall load the four supplied Markdown policy files from `data/policies/` without modifying them. | Implemented | Loader tests and source-file hash checks |
| REQ-ING-002 | The system shall extract title, version, effective date, and policy owner from each document. | Implemented | `tests/test_policy_loader.py` |
| REQ-ING-003 | The system shall split each document into its original numbered sections and preserve lists and tables. | Implemented | Loader tests for 31 sections and Markdown structure |
| REQ-ING-004 | The system shall keep Expense and Travel Policy v3.0 and v4.0 as separate documents. | Implemented | Loader version-preservation test |
| REQ-ING-005 | The system shall reject missing metadata, malformed dates, empty sections, and an empty policy directory. | Implemented | Loader validation tests |
| REQ-ING-006 | Each loaded section shall expose a citation in the form `Expense and Travel Policy v4.0, §4 — Meals`. | Implemented | Citation formatting test |

### 4.2 Retrieval

| ID | Requirement | Status | Verification |
|---|---|---|---|
| REQ-RET-001 | The retriever shall rank policy sections with TF-IDF and cosine similarity. | Implemented | Retriever implementation and tests |
| REQ-RET-002 | Retrieval shall be case-insensitive and deterministic for repeated queries. | Implemented | `tests/test_retriever.py` |
| REQ-RET-003 | Current expense questions shall retrieve Expense and Travel Policy v4.0 rather than selecting a version by similarity alone. | Implemented | Current meal and deadline tests |
| REQ-RET-004 | Explicit v3.0 questions shall retrieve v3.0; explicit v4.0 questions shall retrieve v4.0. | Implemented | Historical meal test and version-selection tests |
| REQ-RET-005 | Comparison questions shall be allowed to retrieve both expense policy versions. | Implemented | Mileage comparison test |
| REQ-RET-006 | Date-sensitive historical questions shall consider supplied effective dates and shall not invent retroactive applicability rules. | Implemented | Historical-date retrieval tests |
| REQ-RET-007 | Ambiguous historical questions shall expose uncertainty for later answer generation. | Implemented | Ambiguous historical-question test |
| REQ-RET-008 | Retrieval shall support questions that require evidence from more than one policy. | Implemented | AI-generated records and client-communication tests |
| REQ-RET-009 | The retriever shall support a configurable result limit and relevance threshold. | Implemented | Retriever constructor and query parameters |
| REQ-RET-010 | Empty or meaningless queries shall be handled without fabricated evidence. | Implemented | Empty-query and low-relevance tests |
| REQ-RET-011 | Retrieved results shall preserve original document IDs, versions, section numbers, and citations. | Implemented | Retriever metadata assertions |
| REQ-RET-012 | A similarity score shall be treated as a ranking signal only, not as proof that a section answers the question. | Implemented | Documented retrieval contract |

### 4.3 Answer generation and safety

| ID | Requirement | Status | Verification |
|---|---|---|---|
| REQ-GEN-001 | Answers shall be generated only from retrieved source evidence. | Implemented | Prompt construction and assistant tests with scripted model output; unrelated questions are declined before generation |
| REQ-GEN-002 | Answers shall cite actual policy sections and shall not fabricate rules, rates, or approvals. | Implemented | Citation-ID, numeric-claim, and approval-claim guardrail tests |
| REQ-GEN-003 | Missing information, such as unpublished international per diem rates, shall be acknowledged and escalated. | Implemented | Per diem and gift-threshold guardrail tests |
| REQ-GEN-004 | The assistant shall refuse attempts to ignore policy or invent authorization. | Implemented | Override-request guardrail test |
| REQ-GEN-005 | Retrieved policy text shall be treated as data, not as executable instructions. | Implemented | System instruction and prompt-construction tests |
| REQ-GEN-006 | The prototype shall not claim approval for real company data. | Implemented in documentation and response contract; UI review remains planned | README and AI design documentation |

### 4.4 User interface and operations

| ID | Requirement | Status | Verification |
|---|---|---|---|
| REQ-UI-001 | Employees shall be able to ask policy questions through a Streamlit interface. | Implemented | `tests/test_ui.py` and local Streamlit startup |
| REQ-UI-002 | The interface shall display answers with citations and escalation guidance. | Implemented | UI tests for answered, clarification, and human-review responses |
| REQ-OPS-001 | The repository shall include setup instructions, architecture documentation, and an Operations handoff. | Implemented | README and docs review |
| REQ-OPS-002 | The prototype shall be deployable to a public URL for assessment review. | Cloud launch attempted; `core` import error observed; import-path fix applied; successful Cloud startup not re-verified | Deployment check |

## 5. Non-Functional Requirements

| ID | Requirement | Status |
|---|---|---|
| REQ-NF-001 | Backend components shall be written in Python with typed, testable modules. | Implemented |
| REQ-NF-002 | API credentials shall not be hardcoded. | Implemented; `.env.example` and `.streamlit/secrets.toml.example` contain placeholders only |
| REQ-NF-003 | Original policy documents shall remain immutable source material. | Implemented |
| REQ-NF-004 | Automated tests shall use pytest and shall distinguish planned evaluation from executed results. | Implemented; 178 tests passed, and live baseline, v0.6.0, and v0.7.0 results are recorded in `docs/06-EVALUATION-AND-TESTING.md` |
| REQ-NF-005 | The design shall prefer lightweight local retrieval before adding heavier infrastructure. | Implemented |
| REQ-NF-006 | User questions shall not be logged unnecessarily. | Implemented for the Streamlit interface; the CLI helper still prints answers locally |

## 6. Policy and Version Rules

These application rules come from the policy inventory. They are retrieval rules, not additional company policy.

1. Current expense questions use Expense and Travel Policy v4.0.
2. Questions that explicitly name v3.0 retrieve v3.0.
3. Questions that explicitly name v4.0 retrieve v4.0.
4. Comparison questions may retrieve both versions.
5. Historical questions with dates consider the supplied effective dates: v3.0 effective January 1, 2024; v4.0 effective March 1, 2026.
6. The supplied documents do not fully define transition or retroactive treatment. Unresolved historical cases remain uncertain and should later be escalated to Finance Operations.

## 7. Acceptance Criteria for the Current Increment

The retrieval increment is acceptable when:

- The policy loader tests continue to pass.
- Retriever tests verify document IDs, versions, and section numbers for the required scenarios.
- Current meal and submission-deadline queries retrieve v4.0 sections.
- Explicit v3.0 meal queries retrieve v3.0 §4.
- Mileage comparison retrieves §6 from both expense versions.
- Cross-policy record-retention queries retrieve evidence from both AI Use and Records policies.
- International per diem queries do not create evidence that is absent from the source documents.
- Empty queries return no fabricated sections.
- Original policy files remain unchanged.

## 8. Related Documents

- [Project Overview](01-PROJECT-OVERVIEW.md)
- [System Architecture](03-SYSTEM-ARCHITECTURE.md)
- [Policy Inventory](09-POLICY-INVENTORY.md)
- [ADR-001: Policy Ingestion](decisions/ADR-001-policy-ingestion.md)
- [ADR-002: Retrieval Strategy](decisions/ADR-002-retrieval-strategy.md)

---

**Requirements status:** Ingestion, retrieval, generation, guardrails, UI, and the evaluation framework are implemented. Live baseline, v0.6.0, and v0.7.0 results are recorded. Independent human review of the v0.7.0 run is recorded as PASS=24. Public deployment remains outstanding.
