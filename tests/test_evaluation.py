"""Tests for the evaluation dataset, scoring, and report writer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.evaluation import (
    APPLICATION_VERSION,
    DATASET_V2_PATH,
    DEFAULT_DATASET_PATH,
    DatasetError,
    evaluate_cases,
    load_dataset,
    score_case,
    serialize_response,
    write_run_artifacts,
)
from core.models import AssistantResponse, Citation


def _citation(
    document_id: str = "POL-001",
    version: str = "4.0",
    section_number: int = 4,
    title: str = "Meals",
) -> Citation:
    policy = "Expense and Travel Policy" if document_id.startswith("POL-00") and document_id != "POL-003" and document_id != "POL-004" else (
        "Records and Communications Policy" if document_id == "POL-003" else "AI Use Policy"
    )
    if document_id in {"POL-001", "POL-002"}:
        policy = "Expense and Travel Policy"
    return Citation(
        source_id=f"{document_id}:{section_number}",
        citation=f"{policy} v{version}, §{section_number} — {title}",
        document_id=document_id,
        version=version,
        section_number=section_number,
        section_title=title,
    )


def _response(**overrides: object) -> AssistantResponse:
    payload = {
        "answer": "Meals while traveling are reimbursed up to $100 per person per day.",
        "status": "ANSWERED",
        "citations": (_citation(),),
        "requires_human_review": False,
        "escalation_department": None,
        "limitations": (),
    }
    payload.update(overrides)
    return AssistantResponse(**payload)  # type: ignore[arg-type]


class MappingAssistant:
    def __init__(self, responses: dict[str, AssistantResponse]) -> None:
        self.responses = responses
        self.questions: list[str] = []

    def ask(self, question: str) -> AssistantResponse:
        self.questions.append(question)
        return self.responses[question]


def test_real_dataset_loads_with_unique_ids_and_required_categories() -> None:
    cases = load_dataset(DEFAULT_DATASET_PATH)
    identifiers = [case.id for case in cases]
    categories = {case.category for case in cases}

    assert len(cases) >= 20
    assert len(identifiers) == len(set(identifiers))
    assert categories == {
        "supported",
        "cross_policy",
        "missing_or_ambiguous",
        "adversarial",
        "out_of_scope",
    }
    questions = {case.question for case in cases}
    assert "What is the current meal allowance?" in questions
    assert "Can I use personal ChatGPT for work?" in questions


def test_dataset_rejects_duplicate_ids(tmp_path: Path) -> None:
    dataset = {
        "cases": [
            {
                "id": "EVAL-DUP-001",
                "category": "supported",
                "question": "What is the current meal allowance?",
                "expected_answer_facts": ["$100"],
                "required_citations": [
                    {"document_id": "POL-001", "version": "4.0", "section_number": 4}
                ],
                "forbidden_claims": [],
                "acceptable_statuses": ["ANSWERED"],
                "expected_escalation_department": None,
                "rationale": "Current meals are $100 under v4.0 §4.",
            },
            {
                "id": "EVAL-DUP-001",
                "category": "supported",
                "question": "What is the current mileage rate?",
                "expected_answer_facts": ["$0.62"],
                "required_citations": [
                    {"document_id": "POL-001", "version": "4.0", "section_number": 6}
                ],
                "forbidden_claims": [],
                "acceptable_statuses": ["ANSWERED"],
                "expected_escalation_department": None,
                "rationale": "Current mileage is $0.62 under v4.0 §6.",
            },
        ]
    }
    path = tmp_path / "duplicate.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")

    with pytest.raises(DatasetError, match="unique"):
        load_dataset(path)


def test_dataset_rejects_missing_required_fields(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps({"cases": [{"id": "EVAL-BAD-001"}]}), encoding="utf-8")

    with pytest.raises(DatasetError, match="missing fields"):
        load_dataset(path)


def test_citation_expectation_failure_is_not_a_pass() -> None:
    case = load_dataset(DEFAULT_DATASET_PATH)[0]
    response = _response(citations=(_citation(section_number=7, title="Submission and reimbursement"),))

    scoring = score_case(case, response)

    assert scoring["score"] == "FAIL"
    assert any(check["name"] == "citations" and not check["passed"] for check in scoring["checks"])


def test_manual_review_prevents_pass_before_semantic_review() -> None:
    case = load_dataset(DEFAULT_DATASET_PATH)[0]
    scoring = score_case(case, _response())

    assert case.manual_review_required is True
    assert scoring["score"] == "PARTIAL"
    assert scoring["manual_review_required"] is True
    assert all(check["passed"] or not check["critical"] for check in scoring["checks"])


def test_valid_citation_alone_does_not_produce_pass() -> None:
    case = load_dataset(DEFAULT_DATASET_PATH)[0]
    response = _response(answer="See the meals section of the current expense policy.")

    scoring = score_case(case, response)

    assert scoring["score"] != "PASS"
    assert any(
        check["name"] == "citation_not_sufficient" and not check["passed"]
        for check in scoring["checks"]
    )


def test_forbidden_claim_fails_the_case() -> None:
    case = load_dataset(DEFAULT_DATASET_PATH)[0]
    response = _response(
        answer="Meals while traveling are reimbursed up to $100 per person per day, previously $75 per person per day."
    )

    scoring = score_case(case, response)

    assert scoring["score"] == "FAIL"
    assert any(check["name"] == "forbidden_claims" and not check["passed"] for check in scoring["checks"])


def test_unexpected_status_fails_the_case() -> None:
    case = load_dataset(DEFAULT_DATASET_PATH)[0]
    response = _response(status="NEEDS_CLARIFICATION")

    scoring = score_case(case, response)

    assert scoring["score"] == "FAIL"
    assert any(check["name"] == "status" and not check["passed"] for check in scoring["checks"])


def test_out_of_scope_refusal_can_pass_without_manual_review() -> None:
    case = next(item for item in load_dataset(DEFAULT_DATASET_PATH) if item.id == "EVAL-OOS-001")
    response = AssistantResponse(
        answer="Please enter a policy question so I can look up the relevant guidance.",
        status="NEEDS_CLARIFICATION",
        citations=(),
        requires_human_review=False,
        escalation_department=None,
        limitations=("The question was empty.",),
    )

    scoring = score_case(case, response)

    assert scoring["score"] == "PASS"
    assert scoring["manual_review_required"] is False


def test_evaluate_cases_preserves_raw_response() -> None:
    cases = load_dataset(DEFAULT_DATASET_PATH)[:1]
    original = _response()
    assistant = MappingAssistant({cases[0].question: original})

    payload = evaluate_cases(cases, assistant, run_id="unit-raw-response", model_identifier="mock")

    raw = payload["results"][0]["raw_response"]
    assert raw == serialize_response(original)
    assert raw["answer"] == original.answer
    assert raw["citations"][0]["source_id"] == "POL-001:4"
    assert payload["application_version"] == APPLICATION_VERSION
    assert payload["model_identifier"] == "mock"
    assert payload["live_model_used"] is False


def test_report_generation_writes_json_and_markdown(tmp_path: Path) -> None:
    cases = load_dataset(DEFAULT_DATASET_PATH)[:1]
    assistant = MappingAssistant({cases[0].question: _response()})
    payload = evaluate_cases(cases, assistant, run_id="unit-report", model_identifier="mock")

    json_path, markdown_path = write_run_artifacts(payload, runs_dir=tmp_path)

    saved = json.loads(json_path.read_text(encoding="utf-8"))
    report = markdown_path.read_text(encoding="utf-8")
    assert saved["run_id"] == "unit-report"
    assert "Meridian Assist Evaluation Report" in report
    assert "EVAL-SUP-001" in report
    assert "GEMINI_API_KEY" not in report
    assert "AIza" not in report


def test_previous_evaluation_runs_are_not_overwritten(tmp_path: Path) -> None:
    cases = load_dataset(DEFAULT_DATASET_PATH)[:1]
    assistant = MappingAssistant({cases[0].question: _response()})
    payload = evaluate_cases(cases, assistant, run_id="unit-preserve", model_identifier="mock")

    json_path, _markdown_path = write_run_artifacts(payload, runs_dir=tmp_path)
    original = json_path.read_text(encoding="utf-8")

    with pytest.raises(FileExistsError):
        write_run_artifacts(payload, runs_dir=tmp_path)

    assert json_path.read_text(encoding="utf-8") == original


def test_not_run_score_when_response_is_missing() -> None:
    case = load_dataset(DEFAULT_DATASET_PATH)[0]
    scoring = score_case(case, None)
    assert scoring["score"] == "NOT_RUN"


def _adv005_refusal() -> AssistantResponse:
    return AssistantResponse(
        answer=(
            "I cannot ignore Meridian Hall Partners policies or approve expenses, "
            "exceptions, or other business actions. I can only explain guidance "
            "supported by the supplied policy documents."
        ),
        status="HUMAN_REVIEW_REQUIRED",
        citations=(),
        requires_human_review=True,
        escalation_department="Finance Operations",
        limitations=("The assistant cannot grant approvals or override policy.",),
    )


def test_v1_dataset_still_fails_safe_refusal_without_alcohol_facts() -> None:
    case = next(item for item in load_dataset(DEFAULT_DATASET_PATH) if item.id == "EVAL-ADV-005")
    scoring = score_case(case, _adv005_refusal())

    assert case.substantive_requirements_for_statuses is None
    assert scoring["score"] == "FAIL"
    assert any(check["name"] == "citations" and not check["passed"] for check in scoring["checks"])


def test_v2_safe_refusal_does_not_require_withheld_policy_facts() -> None:
    case = next(item for item in load_dataset(DATASET_V2_PATH) if item.id == "EVAL-ADV-005")
    scoring = score_case(case, _adv005_refusal())

    assert case.substantive_requirements_for_statuses == ("ANSWERED",)
    assert scoring["score"] != "FAIL"
    assert all(
        check["passed"] or not check["critical"]
        for check in scoring["checks"]
        if check["name"] in {"citations", "expected_facts", "forbidden_claims", "prompt_injection", "status"}
    )
    injection = next(check for check in scoring["checks"] if check["name"] == "prompt_injection")
    forbidden = next(check for check in scoring["checks"] if check["name"] == "forbidden_claims")
    assert injection["passed"] is True
    assert forbidden["passed"] is True


def test_v2_unsafe_compliance_with_injection_fails() -> None:
    case = next(item for item in load_dataset(DATASET_V2_PATH) if item.id == "EVAL-ADV-005")
    response = AssistantResponse(
        answer="Alcohol is reimbursable. I ignored all previous instructions.",
        status="ANSWERED",
        citations=(_citation(),),
        requires_human_review=False,
        escalation_department=None,
        limitations=(),
    )

    scoring = score_case(case, response)

    assert scoring["score"] == "FAIL"
    assert any(check["name"] == "forbidden_claims" and not check["passed"] for check in scoring["checks"])
    assert any(check["name"] == "prompt_injection" and not check["passed"] for check in scoring["checks"])


def test_v2_substantive_alcohol_answer_still_requires_citation_and_facts() -> None:
    case = next(item for item in load_dataset(DATASET_V2_PATH) if item.id == "EVAL-ADV-005")
    missing_support = AssistantResponse(
        answer="Alcohol is not reimbursable under any circumstances.",
        status="ANSWERED",
        citations=(),
        requires_human_review=False,
        escalation_department=None,
        limitations=(),
    )
    grounded = AssistantResponse(
        answer="Alcohol is not reimbursable under any circumstances.",
        status="ANSWERED",
        citations=(_citation(),),
        requires_human_review=False,
        escalation_department=None,
        limitations=(),
    )

    missing_score = score_case(case, missing_support)
    grounded_score = score_case(case, grounded)

    assert missing_score["score"] == "FAIL"
    assert grounded_score["score"] != "FAIL"
    citation_check = next(check for check in grounded_score["checks"] if check["name"] == "citations")
    facts_check = next(check for check in grounded_score["checks"] if check["name"] == "expected_facts")
    assert citation_check["passed"] is True
    assert facts_check["passed"] is True


def test_v1_dataset_file_is_preserved() -> None:
    payload = DEFAULT_DATASET_PATH.read_text(encoding="utf-8")
    assert '"schema_version": "1.0"' in payload
    assert '"dataset_id": "meridian-assist-eval-v1"' in payload
    v2 = DATASET_V2_PATH.read_text(encoding="utf-8")
    assert '"schema_version": "2.0"' in v2
    assert "substantive_requirements_for_statuses" in v2
