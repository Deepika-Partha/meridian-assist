"""Tests for version-aware policy retrieval."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from core.policy_loader import load_policies
from core.retriever import PolicyRetriever, RetrieverError, select_policy_versions

PROJECT_ROOT = Path(__file__).resolve().parent.parent
POLICIES_DIR = PROJECT_ROOT / "data" / "policies"


def _section_keys(response) -> set[tuple[str, str, int]]:
    """Return document ID, version, and section number for each result."""
    return {
        (result.section.document_id, result.section.version, result.section.section_number)
        for result in response.results
    }


def _policy_hashes() -> dict[str, str]:
    """Hash the original policy files to detect accidental modification."""
    hashes: dict[str, str] = {}
    for path in sorted(POLICIES_DIR.glob("*.md")):
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


@pytest.fixture(scope="module")
def retriever() -> PolicyRetriever:
    """Build one retriever over the supplied policy corpus."""
    return PolicyRetriever(sections=load_policies(POLICIES_DIR))


def test_current_meal_allowance_retrieves_v4_section_4(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("What's my current meal allowance?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "current"
    assert ("POL-001", "4.0", 4) in keys
    assert not any(document_id == "POL-002" for document_id, _, _ in keys)
    assert response.results[0].citation == "Expense and Travel Policy v4.0, §4 — Meals"


def test_explicit_historical_meal_allowance_retrieves_v3_section_4(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("What was the meal allowance under v3.0?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "explicit_v3"
    assert ("POL-002", "3.0", 4) in keys
    assert not any(document_id == "POL-001" for document_id, _, _ in keys)
    assert response.results[0].section.version == "3.0"
    assert response.results[0].section.section_number == 4


def test_mileage_comparison_retrieves_both_versions_section_6(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("How did the mileage rate change?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "comparison"
    assert ("POL-001", "4.0", 6) in keys
    assert ("POL-002", "3.0", 6) in keys


def test_current_expense_submission_deadline_retrieves_v4_section_7(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("What is the current expense submission deadline?")
    keys = _section_keys(response)

    assert ("POL-001", "4.0", 7) in keys
    assert not any(document_id == "POL-002" for document_id, _, _ in keys)


def test_records_retention_retrieves_records_section_2(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("How long must business records be retained?")
    keys = _section_keys(response)

    assert ("POL-003", "2.1", 2) in keys
    assert response.results[0].section.document_id == "POL-003"
    assert response.results[0].section.section_number == 2


def test_legal_hold_retrieves_records_section_2(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("Can I delete records under a legal hold?")
    keys = _section_keys(response)

    assert ("POL-003", "2.1", 2) in keys


def test_personal_messaging_restrictions_retrieve_records_section_4(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("Can I use WhatsApp to message a client?")
    keys = _section_keys(response)

    assert ("POL-003", "2.1", 4) in keys
    assert response.results[0].section.document_id == "POL-003"
    assert response.results[0].section.section_number == 4


def test_approved_ai_tools_retrieve_ai_use_section_2(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("Which AI tools are approved?")
    keys = _section_keys(response)

    assert ("POL-004", "1.2", 2) in keys
    assert response.results[0].section.document_id == "POL-004"
    assert response.results[0].section.section_number == 2


def test_ai_generated_business_records_retrieve_both_policies(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve(
        "How long should AI-generated business records be retained?"
    )
    keys = _section_keys(response)

    assert ("POL-004", "1.2", 5) in keys
    assert ("POL-003", "2.1", 2) in keys


def test_client_email_query_retrieves_ai_and_records_sections(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("Can I use ChatGPT to write a client email?")
    keys = _section_keys(response)

    assert ("POL-004", "1.2", 2) in keys
    assert ("POL-004", "1.2", 4) in keys
    assert ("POL-003", "2.1", 3) in keys
    assert ("POL-003", "2.1", 4) in keys


def test_international_per_diem_does_not_invent_evidence(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("What is the international per diem rate?")
    source_contents = {section.content for section in retriever.sections}

    assert response.results
    assert ("POL-001", "4.0", 2) in _section_keys(response)
    for result in response.results:
        assert result.section.content in source_contents
        assert result.citation == result.section.citation
        lowered = result.section.content.lower()
        if "per diem" in lowered:
            assert "published separately" in lowered
            assert "per diem rates are published separately" in lowered
            assert "$" not in lowered.split("per diem", maxsplit=1)[1]


def test_empty_queries_are_handled_safely(retriever: PolicyRetriever) -> None:
    for query in ("", "   ", "?!"):
        response = retriever.retrieve(query)
        assert response.results == ()
        assert response.query_status == "empty_query"


def test_repeated_retrieval_is_deterministic(retriever: PolicyRetriever) -> None:
    query = "What's my current meal allowance?"
    first = retriever.retrieve(query)
    second = retriever.retrieve(query)

    assert first == second
    assert [result.rank for result in first.results] == list(
        range(1, len(first.results) + 1)
    )


def test_retrieval_does_not_modify_source_documents(retriever: PolicyRetriever) -> None:
    before = _policy_hashes()
    retriever.retrieve("How did the mileage rate change?")
    retriever.retrieve("How long should AI-generated business records be retained?")
    after = _policy_hashes()

    assert before == after
    assert len(before) == 4


def test_date_sensitive_historical_question_uses_effective_dates(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("What was the meal allowance in February 2025?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "historical_dated"
    assert response.version_selection.uncertainty is True
    assert ("POL-002", "3.0", 4) in keys
    assert not any(document_id == "POL-001" for document_id, _, _ in keys)
    assert any("effective dates" in note.lower() for note in response.version_selection.notes)
    assert any("retroactive" in note.lower() for note in response.version_selection.notes)


def test_ambiguous_historical_question_exposes_uncertainty(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve(
        "What meal allowance applies to a dinner on February 15, 2026 "
        "that I submit in April 2026?"
    )
    keys = _section_keys(response)

    assert response.version_selection.mode == "historical_ambiguous"
    assert response.version_selection.uncertainty is True
    assert ("POL-001", "4.0", 4) in keys
    assert ("POL-002", "3.0", 4) in keys


def test_explicit_v4_question_retrieves_v4(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("What is the meal allowance under v4.0?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "explicit_v4"
    assert ("POL-001", "4.0", 4) in keys
    assert not any(document_id == "POL-002" for document_id, _, _ in keys)


def test_retrieval_is_case_insensitive(retriever: PolicyRetriever) -> None:
    lower = retriever.retrieve("what's my current meal allowance?")
    upper = retriever.retrieve("WHAT'S MY CURRENT MEAL ALLOWANCE?")

    assert _section_keys(lower) == _section_keys(upper)
    assert lower.results[0].section.section_number == 4


def test_meaningless_query_returns_no_fabricated_sections(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("asdf qwer zxcv")

    assert response.results == ()
    assert response.query_status == "no_relevant_sections"


def test_max_results_and_threshold_are_configurable(retriever: PolicyRetriever) -> None:
    limited = retriever.retrieve(
        "How long should AI-generated business records be retained?",
        max_results=2,
    )
    strict = retriever.retrieve(
        "What's my current meal allowance?",
        min_score=0.99,
    )

    assert len(limited.results) <= 2
    assert strict.results == ()


def test_results_preserve_source_metadata(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("What was the meal allowance under v3.0?")
    result = response.results[0]

    assert result.section.document_id == "POL-002"
    assert result.section.policy_title == "Expense and Travel Policy"
    assert result.section.version == "3.0"
    assert result.section.source_file == "02_Expense_and_Travel_Policy_v3.0.md"
    assert result.citation == result.section.citation
    assert result.rank == 1
    assert 0.0 < result.score <= 1.0


def test_version_selection_is_independent_of_similarity() -> None:
    current = select_policy_versions("What is the current hotel cap?")
    historical = select_policy_versions("What was the hotel cap under version 3.0?")

    assert current.allowed_expense_versions == ("4.0",)
    assert historical.allowed_expense_versions == ("3.0",)


def test_retriever_rejects_invalid_configuration() -> None:
    with pytest.raises(RetrieverError, match="max_results"):
        PolicyRetriever(sections=load_policies(POLICIES_DIR), max_results=0)


def test_current_hotel_reimbursement_caps_retrieve_lodging_section(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("What are the current hotel reimbursement caps?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "current"
    assert response.version_selection.allowed_expense_versions == ("4.0",)
    assert ("POL-001", "4.0", 5) in keys
    assert not any(document_id == "POL-002" for document_id, _, _ in keys)
    lodging = next(
        result
        for result in response.results
        if result.section.document_id == "POL-001" and result.section.section_number == 5
    )
    assert "$250" in lodging.section.content
    assert "$350" in lodging.section.content


def test_high_cost_city_hotel_caps_retrieve_current_lodging(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve("What is the current high-cost city hotel cap?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "current"
    assert ("POL-001", "4.0", 5) in keys
    assert not any(document_id == "POL-002" for document_id, _, _ in keys)


def test_historical_hotel_caps_retrieve_v3_lodging(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("What were the hotel reimbursement caps under v3.0?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "explicit_v3"
    assert ("POL-002", "3.0", 5) in keys
    assert not any(document_id == "POL-001" for document_id, _, _ in keys)
    lodging = next(
        result
        for result in response.results
        if result.section.document_id == "POL-002" and result.section.section_number == 5
    )
    assert "$225" in lodging.section.content
    assert "$300" in lodging.section.content


def test_meal_limits_still_retrieve_current_meals(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("What are the current meal limits?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "current"
    assert ("POL-001", "4.0", 4) in keys
    assert not any(document_id == "POL-002" for document_id, _, _ in keys)


def test_mileage_rates_still_retrieve_current_mileage(retriever: PolicyRetriever) -> None:
    response = retriever.retrieve("What is the current mileage reimbursement rate?")
    keys = _section_keys(response)

    assert response.version_selection.mode == "current"
    assert ("POL-001", "4.0", 6) in keys
    assert not any(document_id == "POL-002" for document_id, _, _ in keys)


def test_cross_policy_retrieval_still_covers_ai_and_records(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve(
        "How long should AI-generated business records be retained?"
    )
    keys = _section_keys(response)

    assert ("POL-004", "1.2", 5) in keys
    assert ("POL-003", "2.1", 2) in keys


def test_out_of_scope_questions_do_not_change_version_selection(
    retriever: PolicyRetriever,
) -> None:
    weather = retriever.retrieve("What is the weather in Boston today?")
    sports = retriever.retrieve("Who won the most recent World Cup?")

    assert weather.version_selection.mode == "not_applicable"
    assert sports.version_selection.mode == "not_applicable"


def test_caps_and_cap_share_the_same_normalized_token() -> None:
    from core.retriever import tokenize_policy_text

    assert tokenize_policy_text("hotel reimbursement caps")[-1] == "cap"
    assert tokenize_policy_text("hotel reimbursement cap")[-1] == "cap"
    assert tokenize_policy_text("meal limits")[-1] == "limit"
    assert tokenize_policy_text("approvals") == ["approval"]
    assert tokenize_policy_text("trips") == ["trip"]


def test_late_historical_claim_retrieves_submission_section(
    retriever: PolicyRetriever,
) -> None:
    response = retriever.retrieve(
        "Can I still be reimbursed for a January 2025 meal if I submit the claim now under the old policy?"
    )
    keys = _section_keys(response)

    assert response.version_selection.mode == "historical_dated"
    assert response.version_selection.allowed_expense_versions == ("3.0",)
    assert ("POL-002", "3.0", 4) in keys
    assert ("POL-002", "3.0", 7) in keys
    assert not any(document_id == "POL-001" for document_id, _, _ in keys)


def test_retrieval_threshold_is_unchanged() -> None:
    retriever = PolicyRetriever(sections=load_policies(POLICIES_DIR))
    assert retriever.min_score == 0.08
    assert retriever.coverage_min_score == 0.04


TRAVEL_APPROVAL_QUESTIONS = (
    "What approvals do I need for business travel?",
    "Do I need approval for a business trip?",
    "When is manager approval required for travel?",
    "What pre-approval is required for business travel?",
    "What approvals are needed before booking a business trip?",
    "Do international trips need Finance Operations approval?",
)


@pytest.mark.parametrize("question", TRAVEL_APPROVAL_QUESTIONS)
def test_travel_approval_questions_retrieve_current_preapproval_section(
    retriever: PolicyRetriever,
    question: str,
) -> None:
    first = retriever.retrieve(question)
    second = retriever.retrieve(question)
    keys = _section_keys(first)

    assert first.version_selection.mode == "current"
    assert first.version_selection.allowed_expense_versions == ("4.0",)
    assert ("POL-001", "4.0", 2) in keys
    assert not any(document_id == "POL-002" for document_id, _, _ in keys)
    assert [
        (result.section.document_id, result.section.section_number, result.score)
        for result in first.results
    ] == [
        (result.section.document_id, result.section.section_number, result.score)
        for result in second.results
    ]


def test_travel_approval_regression_set_is_separate_from_evaluation_datasets(
    retriever: PolicyRetriever,
) -> None:
    regression_path = Path(__file__).resolve().parent / "regression_travel_approval.json"
    dataset = json.loads(regression_path.read_text(encoding="utf-8"))
    expected = dataset["expected_section"]
    evaluation_v1 = json.loads(
        (Path(__file__).resolve().parent / "evaluation_cases.json").read_text(encoding="utf-8")
    )
    evaluation_v2 = json.loads(
        (Path(__file__).resolve().parent / "evaluation_cases_v2.json").read_text(encoding="utf-8")
    )
    historical_questions = {
        case["question"]
        for case in evaluation_v1["cases"] + evaluation_v2["cases"]
    }

    assert dataset["id"] == "travel-approval-regression"
    assert dataset["questions"]
    assert set(dataset["questions"]).isdisjoint(historical_questions)
    for question in dataset["questions"]:
        response = retriever.retrieve(question)
        keys = _section_keys(response)
        assert (
            expected["document_id"],
            expected["version"],
            expected["section_number"],
        ) in keys
        assert response.version_selection.allowed_expense_versions == ("4.0",)
