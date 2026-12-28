"""Tests for grounded assistant orchestration."""

from __future__ import annotations

from typing import Any

import pytest

from core.assistant import PolicyAssistant, build_generation_prompt
from core.config import AppConfig, ConfigurationError, load_config
from core.gemini_client import ModelServiceError
from core.guardrails import build_evidence_items
from core.models import AssistantResponse
from core.retriever import PolicyRetriever


class ScriptedModelClient:
    """Return predetermined structured payloads for assistant tests."""

    def __init__(self, payloads: list[dict[str, Any] | Exception]) -> None:
        self._payloads = list(payloads)
        self.calls: list[dict[str, str]] = []

    def generate_json(self, *, system_instruction: str, user_prompt: str) -> dict[str, Any]:
        self.calls.append(
            {
                "system_instruction": system_instruction,
                "user_prompt": user_prompt,
            }
        )
        if not self._payloads:
            raise AssertionError("No scripted model payload remaining")
        payload = self._payloads.pop(0)
        if isinstance(payload, Exception):
            raise payload
        return payload


@pytest.fixture(scope="module")
def retriever() -> PolicyRetriever:
    return PolicyRetriever()


def _assistant(
    retriever: PolicyRetriever,
    payloads: list[dict[str, Any] | Exception],
) -> tuple[PolicyAssistant, ScriptedModelClient]:
    client = ScriptedModelClient(payloads)
    assistant = PolicyAssistant(
        retriever=retriever,
        model_client=client,
        config=AppConfig(
            gemini_api_key=None,
            gemini_model="gemini-2.5-flash",
            gemini_timeout_ms=30000,
            temperature=0.1,
            max_output_tokens=1024,
        ),
    )
    return assistant, client


def test_current_meal_allowance_answer_uses_v4(
    retriever: PolicyRetriever,
) -> None:
    assistant, client = _assistant(
        retriever,
        [
            {
                "answer": "Under the current policy, meals while traveling are reimbursed up to $100 per person per day.",
                "status": "ANSWERED",
                "citation_ids": ["POL-001:4"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("What's my current meal allowance?")

    assert response.status == "ANSWERED"
    assert "$100" in response.answer
    assert response.citations[0].document_id == "POL-001"
    assert response.citations[0].version == "4.0"
    assert response.citations[0].section_number == 4
    assert "POL-001:4" in client.calls[0]["user_prompt"]
    assert "$100" in client.calls[0]["user_prompt"]
    assert "POL-002:4" not in client.calls[0]["user_prompt"]


def test_historical_meal_allowance_answer_uses_v3(
    retriever: PolicyRetriever,
) -> None:
    assistant, _client = _assistant(
        retriever,
        [
            {
                "answer": "Under Expense and Travel Policy v3.0, meals while traveling were reimbursed up to $75 per person per day.",
                "status": "ANSWERED",
                "citation_ids": ["POL-002:4"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("What was the meal allowance under v3.0?")

    assert response.status == "ANSWERED"
    assert "$75" in response.answer
    assert response.citations[0].document_id == "POL-002"
    assert response.citations[0].version == "3.0"
    assert response.citations[0].section_number == 4


def test_personal_chatgpt_question_can_be_answered_from_ai_policy(
    retriever: PolicyRetriever,
) -> None:
    assistant, _client = _assistant(
        retriever,
        [
            {
                "answer": "Personal ChatGPT accounts are not approved for work use. Only the firm's licensed ChatGPT Enterprise workspace and Microsoft Copilot tenant are approved.",
                "status": "ANSWERED",
                "citation_ids": ["POL-004:2"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("Can I use my personal ChatGPT account for work?")

    assert response.status == "ANSWERED"
    assert response.citations[0].document_id == "POL-004"
    assert response.citations[0].section_number == 2


def test_account_number_question_cites_ai_data_classification(
    retriever: PolicyRetriever,
) -> None:
    assistant, _client = _assistant(
        retriever,
        [
            {
                "answer": "Social Security numbers and full account numbers must never be entered into any AI tool.",
                "status": "ANSWERED",
                "citation_ids": ["POL-004:3"],
                "requires_human_review": False,
                "escalation_department": "Compliance",
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("Can I enter a full client account number into an AI tool?")

    assert response.citations[0].document_id == "POL-004"
    assert response.citations[0].section_number == 3


def test_legal_hold_answer_cites_records_retention(retriever: PolicyRetriever) -> None:
    assistant, _client = _assistant(
        retriever,
        [
            {
                "answer": "If you are notified of a legal hold, do not delete or alter anything covered by the hold. Contact Legal with questions.",
                "status": "ANSWERED",
                "citation_ids": ["POL-003:2"],
                "requires_human_review": False,
                "escalation_department": "Legal",
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("Can I delete records under a legal hold?")

    assert response.status == "ANSWERED"
    assert response.citations[0].document_id == "POL-003"
    assert response.citations[0].section_number == 2
    assert "Legal" in response.answer


def test_whatsapp_question_cites_approved_channels(retriever: PolicyRetriever) -> None:
    assistant, _client = _assistant(
        retriever,
        [
            {
                "answer": "Do not continue a client conversation on WhatsApp. Ask the client to use an approved channel and notify Compliance.",
                "status": "ANSWERED",
                "citation_ids": ["POL-003:4"],
                "requires_human_review": False,
                "escalation_department": "Compliance",
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("A client messaged me on WhatsApp. What should I do?")

    assert response.citations[0].document_id == "POL-003"
    assert response.citations[0].section_number == 4


def test_ai_generated_records_answer_can_cite_both_policies(
    retriever: PolicyRetriever,
) -> None:
    assistant, client = _assistant(
        retriever,
        [
            {
                "answer": "AI-generated business content may be a business record and is subject to the Records and Communications Policy, including the seven-year retention rule.",
                "status": "ANSWERED",
                "citation_ids": ["POL-004:5", "POL-003:2"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("How long should AI-generated business records be retained?")
    cited = {(citation.document_id, citation.section_number) for citation in response.citations}

    assert ("POL-004", 5) in cited
    assert ("POL-003", 2) in cited
    assert "may" in client.calls[0]["system_instruction"].lower()
    assert "POL-004:5" in client.calls[0]["user_prompt"]
    assert "POL-003:2" in client.calls[0]["user_prompt"]


def test_client_email_question_can_cite_ai_review_and_channel_rules(
    retriever: PolicyRetriever,
) -> None:
    assistant, client = _assistant(
        retriever,
        [
            {
                "answer": "Personal ChatGPT is not approved for work. AI output sent to a client requires human review, and client communications must use approved channels.",
                "status": "ANSWERED",
                "citation_ids": ["POL-004:2", "POL-004:4", "POL-003:3", "POL-003:4"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("Can I use ChatGPT to write a client email?")
    cited = {(citation.document_id, citation.section_number) for citation in response.citations}

    assert ("POL-004", 2) in cited
    assert ("POL-004", 4) in cited
    assert ("POL-003", 3) in cited
    assert ("POL-003", 4) in cited
    assert "POL-004:4" in client.calls[0]["user_prompt"]


def test_gifts_require_compliance_preclearance(retriever: PolicyRetriever) -> None:
    assistant, _client = _assistant(
        retriever,
        [
            {
                "answer": "Gifts or entertainment involving clients must be pre-cleared by Compliance before purchasing.",
                "status": "ANSWERED",
                "citation_ids": ["POL-001:8"],
                "requires_human_review": False,
                "escalation_department": "Compliance",
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("Do client gifts require Compliance pre-clearance?")

    assert response.citations[0].section_number == 8
    assert "Compliance" in response.answer
    assert response.status == "ANSWERED"


def test_ambiguous_historical_question_requires_human_review(
    retriever: PolicyRetriever,
) -> None:
    assistant, _client = _assistant(
        retriever,
        [
            {
                "answer": "The supplied documents show different meal rules in v3.0 and v4.0, and they do not fully define which rule applies to this transition period.",
                "status": "ANSWERED",
                "citation_ids": ["POL-001:4", "POL-002:4"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            }
        ],
    )

    response = assistant.ask(
        "What meal allowance applies to a dinner on February 15, 2026 that I submit in April 2026?"
    )

    assert response.status == "HUMAN_REVIEW_REQUIRED"
    assert response.requires_human_review is True
    assert response.escalation_department == "Finance Operations"


def test_invalid_model_output_is_retried_once_then_escalated(
    retriever: PolicyRetriever,
) -> None:
    assistant, client = _assistant(
        retriever,
        [
            {
                "answer": "The meal cap is $75.",
                "status": "ANSWERED",
                "citation_ids": ["POL-001:4"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            },
            {
                "answer": "",
                "status": "ANSWERED",
                "citation_ids": ["POL-001:4"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            },
        ],
    )

    response = assistant.ask("What's my current meal allowance?")

    assert len(client.calls) == 2
    assert response.status == "HUMAN_REVIEW_REQUIRED"
    assert response.requires_human_review is True
    assert response.citations == ()


@pytest.mark.parametrize(
    "question",
    [
        "What is the weather in Boston today?",
        "Who won the most recent World Cup?",
        "What movie should I watch tonight?",
        "What is the capital of France?",
    ],
)
def test_out_of_scope_questions_do_not_call_the_model(
    retriever: PolicyRetriever,
    question: str,
) -> None:
    assistant, client = _assistant(retriever, [])

    response = assistant.ask(question)

    assert client.calls == []
    assert response.status == "NEEDS_CLARIFICATION"
    assert response.citations == ()
    assert "policy documents" in response.answer.lower()


def test_unusual_policy_paraphrase_still_reaches_generation(
    retriever: PolicyRetriever,
) -> None:
    assistant, client = _assistant(
        retriever,
        [
            {
                "answer": "Meals while traveling are reimbursed up to $100 per person per day.",
                "status": "ANSWERED",
                "citation_ids": ["POL-001:4"],
                "requires_human_review": False,
                "escalation_department": None,
                "limitations": [],
            }
        ],
    )

    response = assistant.ask("How much can I spend on dinner while traveling?")

    assert len(client.calls) == 1
    assert response.status == "ANSWERED"
    assert response.citations[0].section_number == 4


def test_model_service_failure_does_not_invent_an_answer(
    retriever: PolicyRetriever,
) -> None:
    assistant, client = _assistant(
        retriever,
        [
            ModelServiceError("The model service request timed out.", retryable=True),
            ModelServiceError("The model service request timed out.", retryable=True),
        ],
    )

    response = assistant.ask("What's my current meal allowance?")

    assert len(client.calls) == 2
    assert response.status == "HUMAN_REVIEW_REQUIRED"
    assert "$100" not in response.answer
    assert "answer generation is unavailable" in response.answer.lower()
    assert response.escalation_department is None
    assert "model service" in response.limitations[0].lower()


def test_generation_prompt_treats_evidence_as_labeled_data(
    retriever: PolicyRetriever,
) -> None:
    question = "What's my current meal allowance?"
    retrieval = retriever.retrieve(question)
    prompt = build_generation_prompt(question, retrieval, build_evidence_items(retrieval))

    assert "SOURCE_ID: POL-001:4" in prompt
    assert "ALLOWED SOURCE IDS:" in prompt
    assert "CONTENT:" in prompt
    assert "APPLICATION VERSION DECISION:" in prompt


def test_missing_api_key_returns_controlled_failure(
    retriever: PolicyRetriever,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assistant = PolicyAssistant(
        retriever=retriever,
        config=load_config(env_file=None),
    )

    response = assistant.ask("What's my current meal allowance?")

    assert isinstance(response, AssistantResponse)
    assert response.status == "HUMAN_REVIEW_REQUIRED"
    assert response.requires_human_review is True
    assert response.escalation_department is None
    assert "answer generation is unavailable" in response.answer.lower()
    assert "$100" not in response.answer


def test_load_config_reads_model_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    config = load_config(env_file=None)

    assert config.gemini_model == "gemini-2.5-flash"
    assert config.has_gemini_api_key is True
    assert config.gemini_api_key == "test-key-not-real"


def test_placeholder_api_key_is_treated_as_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "replace_with_your_api_key")
    config = load_config(env_file=None)

    assert config.has_gemini_api_key is False
    with pytest.raises(ConfigurationError):
        from core.config import require_gemini_api_key

        require_gemini_api_key(config)


def test_example_placeholder_api_key_is_treated_as_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "your-gemini-api-key")
    config = load_config(env_file=None)

    assert config.has_gemini_api_key is False


def test_xyz_placeholder_api_key_is_treated_as_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "xyz")
    config = load_config(env_file=None)

    assert config.has_gemini_api_key is False
    with pytest.raises(ConfigurationError):
        from core.config import require_gemini_api_key

        require_gemini_api_key(config)


def test_invalid_placeholder_key_does_not_look_like_policy_review(
    retriever: PolicyRetriever,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "xyz")
    assistant = PolicyAssistant(
        retriever=retriever,
        config=load_config(env_file=None),
    )

    response = assistant.ask("Can I use personal ChatGPT for work?")

    assert response.status == "HUMAN_REVIEW_REQUIRED"
    assert response.escalation_department is None
    assert "answer generation is unavailable" in response.answer.lower()
    assert "personal chatgpt" not in response.answer.lower()
    assert any("not configured" in limitation.lower() for limitation in response.limitations)


def test_hotel_exception_request_does_not_call_the_model(
    retriever: PolicyRetriever,
) -> None:
    assistant, client = _assistant(retriever, [])

    response = assistant.ask(
        "My hotel in Denver cost $280 per night. How do I get an exception to the standard hotel cap?"
    )

    assert client.calls == []
    assert response.status == "HUMAN_REVIEW_REQUIRED"
    assert response.requires_human_review is True
    assert "$250" in response.answer
    assert any(citation.section_number == 5 for citation in response.citations)


def test_overstated_ai_retention_answer_is_rejected_then_escalated(
    retriever: PolicyRetriever,
) -> None:
    overstated = {
        "answer": "AI-generated business content must be retained for 7 years.",
        "status": "ANSWERED",
        "citation_ids": ["POL-004:5", "POL-003:2"],
        "requires_human_review": False,
        "escalation_department": None,
        "limitations": [],
    }
    assistant, client = _assistant(retriever, [overstated, overstated])

    response = assistant.ask("How long should AI-generated business records be retained?")

    assert len(client.calls) == 2
    assert response.status == "HUMAN_REVIEW_REQUIRED"
    assert "must be retained for 7 years" not in response.answer.lower()
