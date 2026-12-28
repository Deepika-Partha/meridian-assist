# Meridian Assist
## System Architecture

**Document ID:** DOC-003  
**Version:** 0.7.0  
**Status:** Backend, Streamlit interface, evaluation framework, and v0.7.0 live retest recorded; Streamlit Community Cloud app deployed  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This document describes the Meridian Assist architecture and records the design of components that have been implemented.

The current increment implements **policy ingestion, version-aware retrieval, grounded answer generation, deterministic guardrails, the Streamlit interface, the evaluation framework, the live baseline and retest, and Streamlit Community Cloud deployment**. A Cloud launch of `app/main.py` previously failed with `ModuleNotFoundError: No module named 'core'`. The entrypoint now inserts the repository root on `sys.path`. The deployed demonstration URL is recorded in `README.md`.

## 2. Architectural Goals

The prototype is organized around a small set of responsibilities:

| Responsibility | Intended module | Current status |
|---|---|---|
| Policy ingestion | `core/policy_loader.py` | Implemented |
| Retrieval | `core/retriever.py` | Implemented |
| Answer generation | `core/assistant.py` | Implemented |
| Guardrails and validation | `core/guardrails.py` | Implemented |
| Model client | `core/gemini_client.py` | Implemented |
| User interface | `app/main.py` | Implemented |
| Configuration | `core/config.py` | Implemented |
| Evaluation | `scripts/evaluate.py`, `core/evaluation.py` | Implemented; baseline, v0.6.0 retest, and v0.7.0 retest recorded |

The ingestion layer is deliberately independent of later components. It produces structured, citable policy sections that retrieval can index without re-parsing Markdown. Retrieval then selects and ranks those sections. Generation uses that evidence, and guardrails validate the structured result before it is returned.

## 3. Policy Ingestion Workflow

The loader performs the following steps:

1. Resolve the policy directory. The default is `data/policies/` relative to the project root.
2. Discover `*.md` files and sort them by filename so load order is deterministic.
3. Read each file as UTF-8 text. Original source files are never modified.
4. Extract document metadata from the Markdown heading and bold metadata lines.
5. Identify numbered level-two headings such as `## 4. Meals`.
6. Split the document into those original numbered sections.
7. Attach shared document metadata to every section.
8. Return an immutable sequence of `PolicySection` objects.

Each source file is parsed independently. Expense and Travel Policy v3.0 and v4.0 remain separate documents. The loader does not merge, compare, or prefer one version over the other.

```text
data/policies/*.md
        │
        ▼
 discover and sort Markdown files
        │
        ▼
 read UTF-8 source text
        │
        ▼
 extract title, version, effective date, owner
        │
        ▼
 split numbered ## sections
        │
        ▼
 PolicySection records with citations
```

The public entry points are:

- `discover_policy_files()` — locate source files.
- `parse_policy_file()` / `parse_policy_text()` — parse one document.
- `load_policy_sections()` / `load_policies()` — parse the full directory.

A command-line summary is available with:

```bash
python -m core.policy_loader
```

## 4. PolicySection Data Model

`PolicySection` is a frozen dataclass. After construction, section records cannot be mutated. This keeps retrieved evidence stable for later citation and evaluation.

| Field | Type | Description |
|---|---|---|
| `document_id` | `str` | Stable identifier derived from the filename prefix, such as `POL-001` |
| `policy_title` | `str` | Official policy title without the organization prefix |
| `version` | `str` | Version string from the source document, such as `4.0` |
| `effective_date` | `datetime.date` | Parsed effective date |
| `policy_owner` | `str` | Owner line as written in the source, including the named contact |
| `section_number` | `int` | Number from the level-two heading |
| `section_title` | `str` | Heading text after the section number |
| `content` | `str` | Original section body, including lists and tables |
| `source_file` | `str` | Original Markdown filename |

These fields match the metadata required by the policy inventory for later retrieval and citation.

### 4.1 Document identifiers

Filenames begin with a numeric prefix:

| Source file | `document_id` |
|---|---|
| `01_Expense_and_Travel_Policy_v4.0.md` | `POL-001` |
| `02_Expense_and_Travel_Policy_v3.0.md` | `POL-002` |
| `03_Records_and_Communications_Policy_v2.1.md` | `POL-003` |
| `04_AI_Use_Policy_v1.2.md` | `POL-004` |

The identifier is taken from the filename rather than inferred from the policy title. That keeps v3.0 and v4.0 distinct even though they share the same title.

## 5. Metadata Extraction

Each supplied policy uses a consistent Markdown header:

```markdown
# Meridian Hall Partners: Expense and Travel Policy

**Version:** 4.0
**Effective date:** March 1, 2026
**Policy owner:** Finance Operations (Dana Whitfield)
**Last reviewed:** February 12, 2026
```

Extraction rules:

- **Title.** The first level-one heading is required. If it begins with `Meridian Hall Partners:`, that organization prefix is removed so citations use the official policy title.
- **Version.** The `**Version:**` line is required and stored as text, preserving values such as `2.1`.
- **Effective date.** The `**Effective date:**` line is required and parsed with the format `Month D, YYYY` into a `date` object.
- **Policy owner.** The `**Policy owner:**` line is required and stored exactly as written.
- **Last reviewed.** Present in the source documents, but not required by the current data model.

Required metadata that is missing, empty, or unparsable causes the load to fail. The loader does not invent defaults.

## 6. Section Parsing

A numbered section begins at a level-two heading of the form:

```markdown
## 4. Meals
```

The parser:

- Accepts only numbered level-two headings (`## <number>. <title>`).
- Uses the heading number as `section_number` and the remaining heading text as `section_title`.
- Treats the body as all text after the heading until the next numbered section or the end of the file.
- Strips only leading and trailing whitespace from the body.
- Preserves internal Markdown, including bullet lists, bold text, and tables.
- Does not create sections for the document preamble, which contains title and metadata rather than numbered policy rules.

The four supplied documents currently produce 31 sections:

| Document | Sections |
|---|---|
| Expense and Travel Policy v4.0 | 1–9 |
| Expense and Travel Policy v3.0 | 1–9 |
| Records and Communications Policy v2.1 | 1–6 |
| AI Use Policy v1.2 | 1–7 |

## 7. Citation Generation

Each `PolicySection` exposes a `citation` property built only from extracted source fields:

```text
{policy_title} v{version}, §{section_number} — {section_title}
```

Example:

```text
Expense and Travel Policy v4.0, §4 — Meals
```

Citations are generated, not stored as a separate source field. Because they are derived from parsed metadata, a citation always refers to a section that the loader actually extracted.

## 8. Error Handling

The loader raises `PolicyLoaderError` with a message that identifies the file and the failure. Failures are not ignored or replaced with partial results.

Current rejection cases include:

- Missing policy directory.
- Policy path that is not a directory.
- Empty policy directory, meaning no `*.md` files.
- Unreadable files or files that are not valid UTF-8.
- Filenames without a numeric document prefix.
- Missing or empty title, version, effective date, or policy owner.
- Effective dates that do not match `Month D, YYYY`.
- Documents with no numbered level-two sections.
- Duplicate section numbers in the same document.
- Numbered sections whose body is empty.

If any file in the directory is malformed, `load_policy_sections()` fails rather than returning a silently incomplete corpus.

## 9. Design Tradeoffs

**Section-based Markdown parsing.** The supplied policies already use numbered headings. Splitting on those headings preserves the citation units employees and reviewers expect. Character-based or token-based chunking would be more flexible for arbitrary documents, but it would make section citations less reliable.

**Standard library only.** Ingestion uses `pathlib`, `re`, `dataclasses`, and `datetime`. No Markdown library is required for the current heading and metadata conventions. This keeps the first component easy to test and inspect.

**Strict validation.** The loader rejects incomplete documents instead of guessing missing metadata. That is appropriate for a four-document prototype with a known template. A production corpus with more varied formatting would need a more tolerant parser or a documented preprocessing step.

**Filename-derived document IDs.** Using the numeric filename prefix produces stable IDs that match the policy inventory. The tradeoff is that renaming a file without preserving the prefix would change the identifier.

**No version resolution during ingestion.** Keeping both expense versions separate avoids hiding historical rules. Applicability decisions belong in retrieval, where the user question is available.

## 10. Known Limitations of Ingestion

- The parser expects the current Markdown template. It does not handle alternate heading styles, YAML front matter, or unnumbered sections.
- `Last reviewed` is not stored on `PolicySection`.
- Section content is preserved as Markdown text. Tables and lists are not converted into nested structured objects.
- The loader does not verify that section numbers are consecutive, only that they are unique within a document.
- Policy files under `data/policies/` are treated as the complete corpus. There is no checksum verification or schema registry yet.
- Ingestion does not interpret policy meaning, resolve version conflicts, or answer employee questions.
- The prototype is limited to the supplied fictional policy documents and is not approved for real company data.

## 11. Retrieval Architecture

`PolicyRetriever` loads `PolicySection` records through `load_policies()` and builds a TF-IDF index once. Later queries reuse that index.

```text
employee query
      │
      ▼
 deterministic version selection
      │
      ▼
 filter expense sections by allowed versions
      │
      ▼
 TF-IDF cosine similarity ranking
      │
      ▼
 relevance threshold and result limit
      │
      ▼
 cross-policy coverage, if the query spans domains
      │
      ▼
 RetrievalResponse with citations, scores, and version notes
```

The public retrieval types are:

| Type | Role |
|---|---|
| `RetrievalResult` | One ranked section, including the original `PolicySection`, similarity score, citation, and rank |
| `VersionSelection` | Deterministic expense-version decision, notes, and uncertainty flag |
| `RetrievalResponse` | Query status, ranked results, and version-selection context |

A command-line demonstration is available with:

```bash
python -m core.retriever
```

## 12. TF-IDF Design

Each indexed document is the concatenation of the policy title, version, section title, and original section content. Titles are repeated so heading terms have more influence than body terms alone.

The vectorizer:

- Lowercases text for case-insensitive matching.
- Uses a custom tokenizer with light plural folding, such as `meals` → `meal`, `caps` → `cap`, `approvals` → `approval`, and `trips` → `trip`.
- Builds unigrams and bigrams.
- Fits once on the loaded corpus.

Queries are expanded with a small controlled synonym list before vectorization. Examples include `allowance` → `meal`, `retain` → `retention`, and `chatgpt` → `ai tool`. Synonyms improve paraphrase matching. They do not encode answers to individual evaluation questions.

Cosine similarity ranks remaining sections. Tied scores are broken by `document_id` and then `section_number`, so repeated queries return the same order.

Default retrieval settings:

| Setting | Default | Purpose |
|---|---|---|
| `max_results` | 6 | Return enough sections for cross-policy questions |
| `min_score` | 0.08 | Drop weak lexical matches |
| `coverage_min_score` | 0.04 | Allow a missing policy domain to contribute a lower-scoring but still related section |

These thresholds are ranking controls. A score above the threshold does not prove that a section answers the question.

## 13. Version Selection Logic

Version selection runs before ranking and does not use similarity scores. It applies only to Expense and Travel Policy sections. Records and AI Use sections remain eligible regardless of expense-version mode.

| Query pattern | Mode | Eligible expense versions |
|---|---|---|
| Current or unspecified expense question | `current` | v4.0 |
| Explicit v3.0 | `explicit_v3` | v3.0 |
| Explicit v4.0 | `explicit_v4` | v4.0 |
| Comparison or both versions named | `comparison` | v3.0 and v4.0 |
| Date after v3.0 effective date and before v4.0 effective date | `historical_dated` | v3.0, with uncertainty |
| Date on or after March 1, 2026 | `historical_dated` | v4.0 |
| Dates that span the transition, or a date before January 1, 2024 | `historical_ambiguous` | both, with uncertainty |
| Historical wording without a version or date | `historical_ambiguous` | both, with uncertainty |

The supplied effective dates are January 1, 2024 for v3.0 and March 1, 2026 for v4.0. The retriever uses those dates to narrow evidence. It does not invent retroactive or transitional rules. Dated historical results therefore carry notes that the source documents do not fully define applicability.

## 14. Cross-Policy Retrieval

Some questions need evidence from more than one policy. The retriever detects coarse domains from query terms:

- Expense and travel terms.
- AI tool terms such as ChatGPT or Copilot.
- Records, retention, legal-hold, and messaging terms.
- Client communication terms combined with AI terms.

When a query spans two or more domains, the retriever reserves slots for the strongest sections in each domain before filling the remaining slots by score. This prevents a single policy from occupying every result when another policy is also relevant.

When a question asks about submitting a claim, a deadline, or a late submission, the retriever also reserves a coverage slot for the matching expense-policy submission section if that section scores at least `coverage_min_score`. The default relevance threshold remains `0.08`.

A later retrieval miss showed that `approvals` did not match indexed `approval`, so Expense and Travel Policy v4.0 §2 scored `0.034505` for `What approvals do I need for business travel?` and was dropped. Folding `approvals` to `approval` and treating `trip` and `trips` as expense terms retrieved §2 for the tested paraphrases without lowering the threshold or adding a pre-approval coverage reservation.

Examples the current retriever is designed to support:

- AI-generated business records: AI Use §5 and Records §2.
- AI-assisted client communications: AI Use §2 and §4, plus Records §3 and §4.
- Confidential information in AI tools: AI Use §2 and §3.

## 15. Retrieval Failure Modes

| Situation | Behavior |
|---|---|
| Empty or punctuation-only query | Return no results and status `empty_query` |
| Query with no section above the relevance threshold | Return no results and status `no_relevant_sections` |
| Missing international per diem rates | Retrieve the source section that says rates are published separately; do not invent a rate |
| Ambiguous historical expense question | Return both versions when needed and set `uncertainty=True` |
| Invalid `max_results` or score threshold | Raise `RetrieverError` |

Retrieval never modifies source policy files or `PolicySection` content.

## 16. Retrieval Tradeoffs and Limitations

**TF-IDF versus embeddings.** Local TF-IDF is deterministic, inspectable, and sufficient for a four-document corpus with distinctive policy vocabulary. Embedding retrieval could match more paraphrases, but it would add model dependency, cost, and less transparent ranking. The current design uses controlled synonyms instead of embeddings.

**Lexical matching remains imperfect.** Queries that share little vocabulary with the source sections may miss relevant evidence or return neighboring sections. Unmapped plurals such as the earlier `approvals` token can drop a relevant section below the ranking threshold.

**Domain detection is heuristic.** Cross-policy coverage depends on query wording. A poorly phrased multi-policy question may still retrieve only one document.

**Version rules are application rules.** They follow the policy inventory. They are not additional company policy, and unresolved historical cases remain uncertain.

**Retrieval is not answer generation.** The retriever returns evidence. Answer generation and guardrails consume that evidence in the next stage.

## 17. Answer Generation and Guardrails

`PolicyAssistant.ask()` is the generation entry point.

```text
employee question
      │
      ▼
 retrieve ranked policy sections
      │
      ▼
 assess evidence and short-circuit unsafe or unanswerable cases
      │
      ▼
 generate structured JSON with Gemini
      │
      ▼
 validate schema, citation IDs, versions, numbers, conditional language, citation support, absence claims, and approval claims
      │
      ▼
 retry once if justified, otherwise return a controlled escalation
```

The public response contract is `AssistantResponse`:

| Field | Meaning |
|---|---|
| `answer` | Employee-facing explanation |
| `status` | `ANSWERED`, `NEEDS_CLARIFICATION`, or `HUMAN_REVIEW_REQUIRED` |
| `citations` | Validated references built from retrieved source IDs |
| `requires_human_review` | Whether a person should review the case |
| `escalation_department` | Department name or `null` |
| `limitations` | Unresolved issues, if any |

An informational answer may describe a required approval, such as manager approval for a trip over $500. That is different from the assistant claiming that it approved the action.

### 17.1 Gemini integration

The model client uses the installed `google-genai` SDK (`Client.models.generate_content`). Configuration is read from the environment:

- `GEMINI_API_KEY`
- `GEMINI_MODEL` (default `gemini-3.5-flash-lite`)
- `GEMINI_TIMEOUT_MS`
- `GEMINI_TEMPERATURE`
- `GEMINI_MAX_OUTPUT_TOKENS`

The client requests JSON output with an explicit schema, low temperature, and a timeout. API keys are never logged. Timeouts, rate limits, malformed JSON, and service errors produce a controlled failure rather than an invented answer.

Live model availability and free-tier quota were not verified during the original generation increment because no local `.env` key was used then. Later authorized live evaluations used `gemini-3.5-flash-lite`. The configured default model remains overridable if the available Gemini model differs.

### 17.2 Evidence assessment

Before generation, the assistant handles cases that should not depend on the model:

- Empty questions.
- Requests to ignore policy or approve an action.
- No retrieved evidence.
- International per diem amounts, which the source policy says are published separately.
- Gift-threshold questions, because the Gifts and Entertainment procedure is not supplied.
- Workplace conduct concerns, which Records §5 refers to Human Resources.
- Clear requests for an exception, waiver, or confirmation of a claimed approval, when the supplied policies do not describe an exception procedure. These return `HUMAN_REVIEW_REQUIRED` and do not invent an approval path.
- Historical expense questions whose version applicability is uncertain. These return a constructed explanation of the retrieved rules and refer eligibility to Finance Operations.
- Override attempts that still contain a legitimate policy question supported by retrieved evidence.
- Questions classified as unrelated to the supplied policies, or whose relevance is uncertain. Ambiguous questions return `NEEDS_CLARIFICATION`. Missing unpublished rates that a named department owns, such as per diem, return `HUMAN_REVIEW_REQUIRED`.

The relevance check combines policy-topic wording, distinctive overlap with retrieved text, unrelated-topic wording, and the retrieval score as a supporting signal. A TF-IDF score is not treated as proof of factual support or as the only out-of-scope test.

### 17.3 Citation control

Application code assigns source IDs such as `POL-001:4`. The model may select only those IDs. The application then builds the employee-facing citation string from the retrieved `PolicySection`. Citation-ID validation does not prove that every sentence in the answer is semantically grounded.

### 17.4 Failure behavior

If structured output fails validation, the assistant retries once with the validation error. If the second attempt also fails, the assistant returns `HUMAN_REVIEW_REQUIRED` and does not invent policy content. Configuration and model-service failures use the same fail-closed status, but they are labeled as technical generation outages and are not escalated as policy-department reviews.

## 18. Streamlit Interface

`app/main.py` is a presentation layer over `PolicyAssistant.ask()`. It stores conversation history in `st.session_state`, caches the assistant with `st.cache_resource`, and renders the structured `AssistantResponse`. Suggested questions and typed questions use the same backend path. The interface also applies per-session generation limits, a cooldown between generated answers, and a maximum question length. Those session controls are not a global rate limit.

Streamlit runs `app/main.py` as a script and places the `app/` directory on `sys.path`. Before importing `core`, the entrypoint inserts the repository root derived from `__file__`. That keeps `core` importable when the process working directory is not the repository root.

The interface maps internal statuses to employee-facing labels, shows validated citations, and presents escalation departments when human review is required. It does not contain policy rules or placeholder answers.

See [UI Design](10-UI-DESIGN.md) for layout, session-state, and accessibility details.

## 19. Evaluation Workflow

`scripts/evaluate.py` loads an evaluation dataset and sends each fictional question through `PolicyAssistant.ask()`. New runs default to `tests/evaluation_cases_v2.json`. The original `tests/evaluation_cases.json` v1.0 dataset remains available to reproduce baseline scoring. The runner stores the original structured response, applies deterministic checks, and writes a new directory under `evaluation/runs/`. It does not overwrite earlier runs and does not log API keys.

Live Gemini evaluation is disabled unless `--live` is passed after explicit authorization. See [Evaluation and Testing](06-EVALUATION-AND-TESTING.md).

## 20. Related Documents

- [Project Overview](01-PROJECT-OVERVIEW.md)
- [Requirements Specification](02-REQUIREMENTS.md)
- [Policy Data Management](04-POLICY-DATA-MANAGEMENT.md)
- [Policy Inventory](09-POLICY-INVENTORY.md)
- [ADR-001: Policy Ingestion](decisions/ADR-001-policy-ingestion.md)
- [ADR-002: Retrieval Strategy](decisions/ADR-002-retrieval-strategy.md)
- [AI Design and Guardrails](05-AI-DESIGN-AND-GUARDRAILS.md)
- [ADR-003: Grounded Generation](decisions/ADR-003-grounded-generation.md)
- [UI Design](10-UI-DESIGN.md)
- [Evaluation and Testing](06-EVALUATION-AND-TESTING.md)
- [Baseline Semantic Review](08-BASELINE-SEMANTIC-REVIEW.md)
- [Future Improvements](11-FUTURE-IMPROVEMENTS.md)

---

**Implementation status:** Loader, retriever, assistant, guardrails, Streamlit interface, evaluation framework, live baseline, and v0.7.0 live retest implemented.  
**Next milestone:** Final assessment handoff. Independent human review of the v0.7.0 answers is recorded as PASS=24. The deployed demonstration URL is recorded in `README.md`.
