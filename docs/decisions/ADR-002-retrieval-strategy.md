# ADR-002: Version-Aware TF-IDF Retrieval

**Status:** Accepted  
**Date:** 2026-12-27  
**Project:** Meridian Assist

---

## Context

After ingestion, Meridian Assist has 31 immutable policy sections. The retriever must find relevant sections for employee questions while preserving:

- Current versus historical Expense and Travel rules.
- Explicit requests for v3.0 or v4.0.
- Comparison questions that need both versions.
- Cross-policy evidence, such as AI-generated business records.
- Traceable citations and original metadata.

The corpus is small, local, and written in distinctive policy language. The prototype should remain inspectable and testable without an external embedding service.

## Decision

Use scikit-learn TF-IDF vectorization and cosine similarity to rank policy sections.

Keep version selection separate from ranking:

1. Classify the query with deterministic rules from the policy inventory.
2. Filter Expense and Travel sections to the eligible versions.
3. Rank remaining sections by TF-IDF similarity.
4. Apply a relevance threshold and result limit.
5. Reserve result slots when a query spans more than one policy domain.
6. When a question names meals, lodging, or submission, reserve the matching expense section for each allowed version.

Return ranked `RetrievalResult` objects plus version-selection notes. Do not treat a similarity score as proof that a section answers the question.

Add light query normalization, plural folding, and a controlled synonym list so paraphrases such as "meal allowance" can match the Meals section. Plural folding includes policy terms such as `caps` → `cap`, `approvals` → `approval`, and `trips` → `trip`. Questions that name a trip are expense and travel questions for version selection. The default relevance threshold remains 0.08. Do not hardcode answers to evaluation questions.

## Alternatives Considered

### Similarity-only version selection

Always return the highest-scoring expense section, even if it comes from the wrong version.

This is simpler, but v3.0 and v4.0 share most of their wording. Similarity alone can retrieve a historical meal cap for a current question, or the reverse.

### Embedding-based retrieval

Encode sections and queries with a sentence-transformer or API embedding model.

Embeddings can improve paraphrase matching. They add another model dependency, make ranking harder to explain, and are unnecessary for the current four-document corpus. The prototype already plans to use Gemini for later answer generation; retrieval can remain local and deterministic.

### Keyword or Boolean search only

Require exact term overlap with no ranking model.

This is easy to inspect, but it handles paraphrases and multi-section ranking poorly. TF-IDF keeps the implementation local while providing graded relevance.

### Hardcoded evaluation routes

Map known assessment questions directly to section IDs.

This would make a demo look reliable and would fail as soon as employees phrase questions differently. Retrieval must generalize from policy text and documented version rules.

## Consequences

**Positive**

- Ranking is local, repeatable, and easy to test.
- Version rules remain visible and independent of scores.
- Cross-policy questions can return evidence from more than one document.
- Citations continue to come from ingested section metadata.

**Negative**

- Lexical retrieval can miss unusual paraphrases.
- Domain detection for cross-policy coverage is heuristic.
- Thresholds were chosen for this small corpus and may need retuning if the corpus grows.
- Historical date handling can narrow evidence, but it cannot resolve transition rules the source documents leave unspecified.

## Related Documents

- [System Architecture](../03-SYSTEM-ARCHITECTURE.md)
- [Policy Data Management](../04-POLICY-DATA-MANAGEMENT.md)
- [Policy Inventory](../09-POLICY-INVENTORY.md)
- [ADR-001: Policy Ingestion](ADR-001-policy-ingestion.md)
