# Meridian Assist
## User Interface Design

**Document ID:** DOC-010  
**Version:** 0.7.0  
**Status:** Streamlit interface implemented; public-demo protections added; Streamlit Community Cloud app deployed  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This document describes the Streamlit interface for Meridian Assist. The UI presents validated assistant responses. It does not contain policy rules or generate answers of its own.

## 2. Layout Decisions

The application uses a centered conversation layout with a persistent sidebar.

- **Header.** Meridian Hall Partners branding, the Meridian Assist name, the subtitle “Your guide to Meridian Hall Partners policies,” and a visible Prototype badge.
- **Prototype notice.** A trust notice appears above the conversation and again in the sidebar. It states that this is a fictional-company demonstration, that it is not a production-approved enterprise AI system, that users must not enter real confidential, client, financial, or personal information, that questions requiring generation are sent to the configured external model provider, and that answers are informational and may require human review. It does not claim that the provider never retains submitted questions.
- **Welcome state.** When the chat is empty, the interface shows a welcome message and four suggested questions.
- **Conversation.** Employee and assistant turns use Streamlit chat messages. The chat input remains available at the bottom of the page.
- **Sidebar.** About text, supported policy categories, source documents and versions, a clear-chat control, and the privacy notice.

The visual system uses deep navy, muted teal, and soft neutral backgrounds. Styling is limited to a small CSS block for the header, notice, and status labels. Native Streamlit components are used for buttons, chat, expanders, and alerts.

## 3. Status Presentation

Internal status codes are not shown to employees.

| Backend status | Employee-facing label | Presentation |
|---|---|---|
| `ANSWERED` | Policy guidance | Answer, optional limitations, and policy sources |
| `NEEDS_CLARIFICATION` | More information needed | Explanation of what is needed; conversation is preserved |
| `HUMAN_REVIEW_REQUIRED` | Human review required | Explanation, escalation department when known, and a statement that the response is not an approval |

Configuration failures are rewritten as a safe message that does not mention API keys or environment variable names. Model-service and configuration failures are shown as “Answer generation unavailable” so they are not confused with a policy question that needs department review.

## 4. Citation Experience

Citations come only from the validated `AssistantResponse`. Each source shows:

- The canonical citation string
- Version
- Section number
- Section heading

When the loaded policy section can be matched by document ID and section number, the UI also shows a short excerpt from the original section content. The interface does not invent quotations or reconstruct missing metadata.

## 5. Session-State Handling

- `messages` stores the conversation, including the structured assistant response.
- `pending_question` lets the employee’s question appear immediately, then processes it on the next rerun with a spinner.
- `assistant_override` is reserved for automated UI tests.
- `generation_request_count` and `last_generation_monotonic` enforce the per-session generation limit and cooldown.
- The assistant and policy sections are stored with `st.cache_resource` so the TF-IDF index is not rebuilt on every rerender.
- Clear chat resets conversation state and leaves the cached assistant and session generation counters in place.

The interface rejects questions longer than `DEMO_MAX_QUESTION_CHARS`, waits `DEMO_COOLDOWN_SECONDS` between generated answers, and stops generated answers after `DEMO_MAX_GENERATION_REQUESTS` in the same session. Deterministic short-circuit responses remain available after the generation limit. These session controls are not authentication and are not a global rate limit.

Suggested questions and typed questions use the same `PolicyAssistant.ask()` path.

## 6. Accessibility and Usability

- Text uses dark navy or charcoal on light backgrounds.
- Native Streamlit buttons and chat input remain keyboard accessible.
- Loading is shown with a spinner.
- Errors are concise and do not include stack traces.
- Long answers remain in the normal document flow.
- Citations are placed in an expandable section.
- The empty chat state is a first-class welcome view.

## 7. Known Limitations

- Live Gemini answers were not exercised during UI verification.
- Citation excerpts are truncated for readability.
- Streamlit’s default chat layout is used rather than a custom message composer.
- The prototype is not approved for real company data.
- Visual appearance can vary slightly by browser and Streamlit theme rendering.

## 8. Related Documents

- [System Architecture](03-SYSTEM-ARCHITECTURE.md)
- [Requirements Specification](02-REQUIREMENTS.md)
- [AI Design and Guardrails](05-AI-DESIGN-AND-GUARDRAILS.md)
- [Public Demonstration Preparation](15-PUBLIC-DEMO.md)
