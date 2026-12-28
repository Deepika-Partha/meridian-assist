# Meridian Assist
## Policy Data Management

**Document ID:** DOC-004  
**Version:** 0.7.0  
**Status:** Ingestion and retrieval indexing implemented; source policy files remain unchanged  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This document describes how Meridian Assist stores, loads, versions, and indexes the supplied policy materials.

The original Markdown files are the source of truth. Application code may read and index those files. It must not rewrite policy language.

## 2. Source Corpus

| Document ID | File | Title | Version | Effective date |
|---|---|---|---|---|
| POL-001 | `data/policies/01_Expense_and_Travel_Policy_v4.0.md` | Expense and Travel Policy | 4.0 | March 1, 2026 |
| POL-002 | `data/policies/02_Expense_and_Travel_Policy_v3.0.md` | Expense and Travel Policy | 3.0 | January 1, 2024 |
| POL-003 | `data/policies/03_Records_and_Communications_Policy_v2.1.md` | Records and Communications Policy | 2.1 | January 15, 2025 |
| POL-004 | `data/policies/04_AI_Use_Policy_v1.2.md` | AI Use Policy | 1.2 | September 1, 2025 |

The corpus currently contains 31 numbered sections. Both expense versions are retained.

## 3. Source Integrity Rules

- Treat files in `data/policies/` as immutable.
- Preserve version numbers, effective dates, and policy owners.
- Do not merge v3.0 and v4.0 into a single expense document.
- Do not add inferred rules to the source files.
- Keep citations tied to extracted section metadata.

The loader reads files as UTF-8 and returns in-memory `PolicySection` objects. Retrieval indexes those objects and does not write back to disk.

## 4. Ingestion Output

Each numbered section becomes a frozen `PolicySection` with:

- `document_id`
- `policy_title`
- `version`
- `effective_date`
- `policy_owner`
- `section_number`
- `section_title`
- `content`
- `source_file`

`load_policies()` is the public ingestion entry point used by retrieval. `load_policy_sections()` remains available and returns the same records.

## 5. Version Management

Expense and Travel Policy v4.0 is the later supplied version and is used for current expense questions. Version 3.0 remains available for explicit historical questions and comparisons.

The source documents provide effective dates. They do not fully specify every transition or retroactive rule. Retrieval therefore:

- Uses effective dates to narrow dated historical questions.
- Marks incomplete historical applicability as uncertain.
- Leaves final explanation and escalation to later answer generation.

Records and Communications Policy and AI Use Policy currently have one supplied version each.

## 6. Retrieval Index

The retriever builds an in-memory TF-IDF index from the loaded sections. The indexed text includes policy title, version, section title, and section content.

Tokenization lowercases text and folds selected policy plurals, including `caps` → `cap`, `limits` → `limit`, `rates` → `rate`, `approvals` → `approval`, and `trips` → `trip`. This matching happens only in the index and query tokenizer. Original policy wording is not rewritten. Questions that name a trip are treated as expense and travel questions for version selection.

The index stores ranking features only. Returned results still point to the original `PolicySection` objects, so citations and source metadata remain unchanged.

The index is rebuilt when a `PolicyRetriever` is constructed. There is no persistent vector store in the current prototype. The default relevance threshold remains `0.08`.

## 7. Known Data Gaps

The supplied corpus does not include:

- International per diem rate tables.
- The Gifts and Entertainment procedure.
- Complete historical transition rules between expense policy versions.
- A lodging or meal exception procedure.
- Workplace conduct procedures beyond the referral to Human Resources.

Retrieval can surface the sections that acknowledge those gaps. It cannot supply the missing rules.

## 8. Change Control

If a policy file is added or replaced:

1. Keep the original wording unchanged after intake.
2. Reload sections and confirm metadata extraction.
3. Rebuild the retrieval index.
4. Rerun loader and retriever tests.
5. Update the policy inventory and this document.

## 9. Related Documents

- [Policy Inventory](09-POLICY-INVENTORY.md)
- [System Architecture](03-SYSTEM-ARCHITECTURE.md)
- [ADR-001: Policy Ingestion](decisions/ADR-001-policy-ingestion.md)
- [ADR-002: Retrieval Strategy](decisions/ADR-002-retrieval-strategy.md)

---

**Implementation status:** Source loading, immutable policy files, and in-memory retrieval indexing are implemented.  
**Next milestone:** Keep source files unchanged during later live retests.
