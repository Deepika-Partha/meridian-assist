# ADR-001: Section-Based Markdown Policy Ingestion

**Status:** Accepted  
**Date:** 2026-12-27  
**Project:** Meridian Assist

---

## Context

Meridian Assist must answer employee policy questions using four supplied Markdown documents. Later retrieval and generation need stable evidence units that preserve:

- Document title, version, effective date, and owner.
- Original numbered sections.
- Lists and tables.
- Distinct historical and current versions of the Expense and Travel Policy.

The source documents already follow a consistent structure: a level-one title, bold metadata lines, and numbered level-two sections. Citations are expected to look like `Expense and Travel Policy v4.0, §4 — Meals`.

The ingestion design therefore has to choose how much document structure to preserve before retrieval begins.

## Decision

Implement a dedicated policy loader that parses each Markdown file into immutable `PolicySection` records using the Python standard library.

The loader will:

1. Discover `.md` files in `data/policies/`.
2. Extract required metadata from the document header.
3. Split each file on numbered level-two headings.
4. Preserve original section bodies.
5. Keep each policy version as a separate document.
6. Fail loudly when required metadata or sections are missing or malformed.

Version selection is deferred to the retrieval layer.

## Alternatives Considered

### Whole-document ingestion

Store each file as a single record and let retrieval or the language model find the relevant passage.

This is simpler, but it weakens citations, mixes unrelated rules, and makes it harder to show that an answer came from a specific section.

### Fixed-size or token-based chunking

Split documents into overlapping windows of a target length.

This is useful for long, unstructured text. The supplied policies are short and already divided into numbered sections. Arbitrary chunks could split a meals rule from its heading or combine text from neighboring sections, which would make citations less precise.

### Third-party Markdown or document-conversion pipelines

Use a Markdown AST library, or convert policies into HTML, PDF, or a vector-store document schema at ingest time.

Those tools can help with irregular documents. They add dependencies and complexity that the current four-file corpus does not require. The heading and metadata patterns are regular enough to parse with explicit rules.

### Language-model extraction

Ask a model to identify sections and metadata.

This would be slower, harder to test, and capable of inventing or dropping policy text. Ingestion should be deterministic and independent of model behavior.

## Consequences

**Positive**

- Citations can be generated directly from parsed section metadata.
- Tests can assert exact titles, versions, dates, section numbers, and preserved Markdown.
- Retrieval can index sections without re-implementing document parsing.
- Historical and current expense rules remain separately addressable.

**Negative**

- The parser is coupled to the current Markdown template.
- Documents that use unnumbered headings or different metadata formatting will be rejected until the loader is extended.
- Tables and lists remain raw Markdown rather than structured objects.

These limitations are acceptable for the prototype because the supplied corpus is small, consistent, and treated as immutable source material.

## Related Documents

- [System Architecture](../03-SYSTEM-ARCHITECTURE.md)
- [Policy Inventory](../09-POLICY-INVENTORY.md)
