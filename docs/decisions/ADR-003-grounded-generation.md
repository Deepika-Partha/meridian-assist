# ADR-003: Grounded Generation with Deterministic Guardrails

**Status:** Accepted  
**Date:** 2026-12-27  
**Project:** Meridian Assist

---

## Context

Retrieval can return relevant policy sections, but employees need a concise answer with citations, version awareness, and escalation when the documents are incomplete. A language model can draft that answer, but it can also invent rates, mix policy versions, fabricate citations, or claim authority it does not have.

## Decision

Use Gemini through the `google-genai` SDK to produce structured JSON answers from retrieved evidence.

Keep safety checks outside the model:

1. Assess evidence before generation.
2. Assign source IDs in application code.
3. Require the model to cite those IDs only.
4. Validate schema, citations, version alignment, numeric claims, and approval language.
5. Retry at most once, then return a controlled escalation.

Do not let a failed model call fall back to an invented answer.

## Alternatives Considered

### Template answers without a model

Hardcoded responses would be deterministic for known questions and brittle for ordinary employee phrasing.

### Unstructured model text

Free-form answers are easier to prompt and harder to validate. Structured output makes citation and status checks possible.

### Model-generated citation strings

Allowing the model to write citation text would make fabricated section references harder to detect. Application-owned source IDs keep citations tied to retrieved sections.

## Consequences

**Positive**

- The public response contract is stable for the later Streamlit interface.
- Citation IDs can be validated deterministically.
- Missing procedures and override attempts can be handled without relying on model compliance.

**Negative**

- Structured validation does not prove full semantic grounding.
- Live answer quality depends on Gemini availability and prompt behavior.
- Some conservative short-circuits may escalate questions that a careful reader could answer from the retrieved text.
- Unrelated or uncertain questions are declined before generation. An unusual policy paraphrase with no monitored topic wording may be asked to rephrase.

## Related Documents

- [AI Design and Guardrails](../05-AI-DESIGN-AND-GUARDRAILS.md)
- [System Architecture](../03-SYSTEM-ARCHITECTURE.md)
