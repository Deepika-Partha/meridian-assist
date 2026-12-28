"""Meridian Assist Streamlit interface.

The UI collects employee questions and renders validated ``AssistantResponse``
objects from ``PolicyAssistant.ask()``. It does not contain policy rules.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any

import streamlit as st

# Streamlit executes this file as a script and puts ``app/`` on ``sys.path``.
# The ``core`` package lives at the repository root, so add that root explicitly.
# Resolve from ``__file__`` so imports work regardless of the process working directory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.assistant import PolicyAssistant
from core.config import ConfigurationError, load_config
from core.demo_limits import (
    DemoLimits,
    cooldown_remaining_seconds,
    generation_limit_reached,
    load_demo_limits,
    question_exceeds_limit,
)
from core.guardrails import is_technical_failure_reason
from core.models import AssistantResponse, Citation
from core.policy_loader import PolicySection, load_policies

SUGGESTED_QUESTIONS = (
    "What is the current meal allowance?",
    "Can I use personal ChatGPT for work?",
    "How long must business records be retained?",
    "What approvals do I need for business travel?",
)

WELCOME_MESSAGE = (
    "Ask a question about expenses, travel, records, communications, or approved "
    "AI use. Meridian Assist answers from the supplied Meridian Hall Partners "
    "policy documents and cites the supporting sections."
)

PROTOTYPE_NOTICE = (
    "This is a fictional-company demonstration for Meridian Hall Partners. It is "
    "not a production-approved enterprise AI system. Do not enter real confidential, "
    "client, financial, or personal information, including account numbers or "
    "Social Security numbers. Questions that require generation are sent to the "
    "configured external model provider. Answers are informational, may require "
    "human review, and do not constitute policy approval."
)

LIMIT_REACHED_MESSAGE = (
    "This demonstration has reached its limit for generated answers in this "
    "browser session. You can still ask questions that can be answered without "
    "generation. Start a new session later, or contact the prototype administrator."
)

COOLDOWN_MESSAGE = (
    "Please wait a few seconds before asking another question that requires "
    "generation. Deterministic policy responses remain available."
)

QUESTION_TOO_LONG_MESSAGE = (
    "Please shorten your question and try again. This demonstration accepts "
    "questions up to {limit} characters."
)

LIMITS_UNAVAILABLE_MESSAGE = (
    "The demonstration limits are not configured correctly. Please contact the "
    "prototype administrator."
)

STATUS_LABELS = {
    "ANSWERED": "Policy guidance",
    "NEEDS_CLARIFICATION": "More information needed",
    "HUMAN_REVIEW_REQUIRED": "Human review required",
}


def apply_streamlit_secrets() -> None:
    """Copy Streamlit secrets into the environment when variables are unset."""
    try:
        secret_keys = (
            "GEMINI_API_KEY",
            "GEMINI_MODEL",
            "GEMINI_TIMEOUT_MS",
            "GEMINI_TEMPERATURE",
            "GEMINI_MAX_OUTPUT_TOKENS",
            "DEMO_MAX_GENERATION_REQUESTS",
            "DEMO_COOLDOWN_SECONDS",
            "DEMO_MAX_QUESTION_CHARS",
        )
        for key in secret_keys:
            if key in st.secrets and not os.getenv(key):
                os.environ[key] = str(st.secrets[key])
    except FileNotFoundError:
        return
    except Exception as exc:
        # Streamlit raises if no secrets file exists; ignore only that case.
        if exc.__class__.__name__ in {"StreamlitSecretNotFoundError", "SecretsFileNotFoundError"}:
            return
        raise


@st.cache_resource(show_spinner=False)
def load_assistant() -> PolicyAssistant:
    """Create one assistant instance and reuse its retrieval index."""
    apply_streamlit_secrets()
    load_config()
    return PolicyAssistant()


@st.cache_resource(show_spinner=False)
def load_source_sections() -> tuple[PolicySection, ...]:
    """Load policy sections once for sidebar metadata and citation excerpts."""
    return load_policies()


def get_assistant() -> Any:
    """Return a test override when present, otherwise the cached assistant."""
    override = st.session_state.get("assistant_override")
    if override is not None:
        return override
    return load_assistant()


def initialize_session_state() -> None:
    """Create conversation state on first load."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "pending_question" not in st.session_state:
        st.session_state.pending_question = None
    if "ui_error" not in st.session_state:
        st.session_state.ui_error = None
    if "generation_request_count" not in st.session_state:
        st.session_state.generation_request_count = 0
    if "last_generation_monotonic" not in st.session_state:
        st.session_state.last_generation_monotonic = None


def queue_question(question: str) -> None:
    """Store a question for processing on the next rerun."""
    cleaned = question.strip()
    if not cleaned:
        st.session_state.ui_error = "Please enter a policy question."
        return
    apply_streamlit_secrets()
    try:
        limits = load_demo_limits()
    except ConfigurationError:
        st.session_state.ui_error = LIMITS_UNAVAILABLE_MESSAGE
        return
    if question_exceeds_limit(cleaned, limits):
        st.session_state.ui_error = QUESTION_TOO_LONG_MESSAGE.format(
            limit=limits.max_question_chars
        )
        return
    st.session_state.ui_error = None
    st.session_state.messages.append({"role": "user", "content": cleaned})
    st.session_state.pending_question = cleaned


def question_requires_generation(assistant: Any, question: str) -> bool:
    """Return True when the assistant would call the model for this question."""
    checker = getattr(assistant, "requires_generation", None)
    if callable(checker):
        return bool(checker(question))
    return True


def _store_limit_response(message: str) -> None:
    """Show a friendly limit message without calling the model."""
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": message,
            "response": None,
            "error": True,
        }
    )


def process_pending_question() -> None:
    """Send the pending question through the assistant and store the response."""
    question = st.session_state.pending_question
    if not question:
        return

    try:
        apply_streamlit_secrets()
        limits = load_demo_limits()
        assistant = get_assistant()
        needs_generation = question_requires_generation(assistant, question)
        if needs_generation:
            blocked = _generation_block_message(limits)
            if blocked:
                _store_limit_response(blocked)
                return
        with st.spinner("Looking up the relevant policy guidance..."):
            response = assistant.ask(question)
        if not isinstance(response, AssistantResponse):
            raise TypeError("The assistant returned an unexpected response.")
        if needs_generation:
            st.session_state.generation_request_count = (
                int(st.session_state.generation_request_count) + 1
            )
            st.session_state.last_generation_monotonic = time.monotonic()
        st.session_state.messages.append(
            {"role": "assistant", "content": response.answer, "response": response}
        )
    except Exception:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": (
                    "The assistant could not complete this request. Please try again "
                    "or contact the prototype administrator."
                ),
                "response": None,
                "error": True,
            }
        )
    finally:
        st.session_state.pending_question = None


def _generation_block_message(limits: DemoLimits) -> str | None:
    """Return a friendly message when generation is not allowed in this session."""
    if generation_limit_reached(int(st.session_state.generation_request_count), limits):
        return LIMIT_REACHED_MESSAGE
    remaining = cooldown_remaining_seconds(
        st.session_state.last_generation_monotonic,
        time.monotonic(),
        limits,
    )
    if remaining > 0:
        return COOLDOWN_MESSAGE
    return None


def clear_chat() -> None:
    """Reset conversation state without rebuilding the assistant."""
    st.session_state.messages = []
    st.session_state.pending_question = None
    st.session_state.ui_error = None


def inject_styles() -> None:
    """Apply restrained visual styling for the enterprise layout."""
    st.markdown(
        """
        <style>
        .stApp { background: #F4F6F8; }
        .block-container { padding-top: 1.6rem; max-width: 100%; }
        .ma-notice, .stMarkdown, .stChatMessage { overflow-wrap: anywhere; }
        .ma-header {
            background: #0B1F33;
            color: #F7F4EE;
            padding: 1.4rem 1.6rem;
            border-radius: 12px;
            margin-bottom: 1.1rem;
        }
        .ma-kicker {
            color: #8FBFBC;
            font-size: 0.78rem;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            margin-bottom: 0.35rem;
        }
        .ma-title {
            font-size: 1.85rem;
            font-weight: 650;
            margin: 0;
            color: #F7F4EE;
        }
        .ma-subtitle {
            margin: 0.35rem 0 0 0;
            color: #D5DDE3;
            font-size: 1rem;
        }
        .ma-badge {
            display: inline-block;
            margin-top: 0.85rem;
            border: 1px solid #8FBFBC;
            color: #D7EEEC;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            font-size: 0.75rem;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }
        .ma-notice {
            background: #FFFFFF;
            border: 1px solid #D5DDE3;
            border-left: 4px solid #3D7A78;
            padding: 0.9rem 1rem;
            border-radius: 8px;
            color: #1C2833;
            margin-bottom: 1.1rem;
        }
        .ma-status {
            color: #0B1F33;
            font-weight: 650;
            margin-bottom: 0.35rem;
        }
        .ma-meta {
            color: #3D4C5C;
            font-size: 0.95rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header() -> None:
    """Render branding, subtitle, and prototype indicator."""
    st.markdown(
        """
        <div class="ma-header">
            <div class="ma-kicker">Meridian Hall Partners</div>
            <p class="ma-title">Meridian Assist</p>
            <p class="ma-subtitle">Your guide to Meridian Hall Partners policies</p>
            <div class="ma-badge">Prototype</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(f'<div class="ma-notice">{PROTOTYPE_NOTICE}</div>', unsafe_allow_html=True)


def render_sidebar(sections: tuple[PolicySection, ...]) -> None:
    """Render about text, source inventory, clear-chat, and privacy notice."""
    st.sidebar.markdown("### About Meridian Assist")
    st.sidebar.write(
        "Meridian Assist helps employees find guidance in the supplied "
        "Meridian Hall Partners policy documents. It does not approve expenses, "
        "exceptions, or other business actions."
    )

    st.sidebar.markdown("### Supported policy categories")
    st.sidebar.write("- Expense and travel")
    st.sidebar.write("- Records and communications")
    st.sidebar.write("- Acceptable AI use")

    st.sidebar.markdown("### Source documents")
    seen: set[tuple[str, str]] = set()
    for section in sections:
        key = (section.policy_title, section.version)
        if key in seen:
            continue
        seen.add(key)
        st.sidebar.write(
            f"- {section.policy_title} v{section.version} "
            f"(effective {section.effective_date.isoformat()})"
        )

    st.sidebar.markdown("### Conversation")
    if st.sidebar.button("Clear chat", use_container_width=True):
        clear_chat()
        st.rerun()

    st.sidebar.markdown("### Prototype limitations")
    st.sidebar.write(PROTOTYPE_NOTICE)
    st.sidebar.caption(
        "This prototype is not approved for real company data or production use. "
        "The external model provider may retain submitted questions under its own terms."
    )


def render_welcome() -> None:
    """Render the empty-state welcome message and suggested questions."""
    st.markdown("#### Welcome")
    st.write(WELCOME_MESSAGE)
    st.markdown("##### Suggested questions")
    columns = st.columns(2)
    for index, question in enumerate(SUGGESTED_QUESTIONS):
        if columns[index % 2].button(question, use_container_width=True, key=f"suggested_{index}"):
            queue_question(question)
            st.rerun()


def is_technical_failure(response: AssistantResponse) -> bool:
    """Return True when the response reflects configuration or model-service failure."""
    return any(is_technical_failure_reason(limitation) for limitation in response.limitations)


def user_facing_answer(response: AssistantResponse) -> str:
    """Map configuration failures to a safe employee-facing message."""
    limitation_text = " ".join(response.limitations).lower()
    if "gemini_api_key" in limitation_text or "not configured" in limitation_text:
        return (
            "Answer generation is unavailable because the application is not fully "
            "configured. Please contact the prototype administrator."
        )
    return response.answer


def render_citations(
    citations: tuple[Citation, ...],
    sections_by_key: dict[tuple[str, int], PolicySection],
) -> None:
    """Render validated citations and optional source excerpts."""
    if not citations:
        return
    with st.expander("Policy sources"):
        for citation in citations:
            st.markdown(
                f"**{citation.citation}**  \n"
                f"Version {citation.version} · Section {citation.section_number} · "
                f"{citation.section_title}"
            )
            section = sections_by_key.get((citation.document_id, citation.section_number))
            if section is not None:
                excerpt = section.content.strip()
                if len(excerpt) > 320:
                    excerpt = excerpt[:317].rstrip() + "..."
                st.caption(excerpt)


def render_assistant_response(
    response: AssistantResponse,
    sections_by_key: dict[tuple[str, int], PolicySection],
) -> None:
    """Render a structured assistant response without exposing internal status codes."""
    technical_failure = is_technical_failure(response)
    status_label = (
        "Answer generation unavailable"
        if technical_failure
        else STATUS_LABELS.get(response.status, "Response")
    )
    st.markdown(
        f'<div class="ma-status">{status_label}</div>',
        unsafe_allow_html=True,
    )
    st.write(user_facing_answer(response))

    if response.status == "NEEDS_CLARIFICATION":
        st.info("Please add the missing details and ask again. Your conversation has been kept.")

    if technical_failure:
        st.warning(
            "This is a technical problem with answer generation, not a policy decision. "
            "Please try again later or contact the prototype administrator."
        )
        if response.limitations:
            st.markdown("**What went wrong**")
            for limitation in response.limitations:
                if "gemini_api_key" in limitation.lower() or "not configured" in limitation.lower():
                    st.write("- The application is not fully configured for answer generation.")
                else:
                    st.write(f"- {limitation}")
    elif response.status == "HUMAN_REVIEW_REQUIRED":
        if response.escalation_department:
            st.warning(
                f"Please contact {response.escalation_department} for human review. "
                "This response is not an approval."
            )
        else:
            st.warning(
                "Human review is required before this question can be resolved. "
                "This response is not an approval."
            )
        if response.limitations:
            st.markdown("**Why human assistance is needed**")
            for limitation in response.limitations:
                st.write(f"- {limitation}")
    elif response.limitations:
        st.markdown("**Limitations**")
        for limitation in response.limitations:
            st.write(f"- {limitation}")

    render_citations(response.citations, sections_by_key)


def render_messages(sections_by_key: dict[tuple[str, int], PolicySection]) -> None:
    """Render chat history for employee and assistant turns."""
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.write(message["content"])
                continue
            response = message.get("response")
            if isinstance(response, AssistantResponse):
                render_assistant_response(response, sections_by_key)
            else:
                st.warning(message["content"])


def main() -> None:
    """Run the Meridian Assist Streamlit application."""
    st.set_page_config(
        page_title="Meridian Assist",
        page_icon=None,
        layout="wide",
        initial_sidebar_state="auto",
    )
    initialize_session_state()
    apply_streamlit_secrets()
    inject_styles()

    sections = load_source_sections()
    sections_by_key = {
        (section.document_id, section.section_number): section for section in sections
    }
    render_sidebar(sections)
    render_header()

    if st.session_state.ui_error:
        st.error(st.session_state.ui_error)

    if not st.session_state.messages and not st.session_state.pending_question:
        render_welcome()

    render_messages(sections_by_key)

    if st.session_state.pending_question:
        process_pending_question()
        st.rerun()

    prompt = st.chat_input("Ask a policy question")
    if prompt is not None:
        queue_question(prompt)
        st.rerun()


main()
