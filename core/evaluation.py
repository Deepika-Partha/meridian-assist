"""Evaluation dataset loading, scoring, and report generation for Meridian Assist.

The evaluator runs fictional policy questions through ``PolicyAssistant`` and
records the original response. Deterministic checks never treat a valid citation
alone as a passing result. Semantic accuracy that cannot be decided from those
checks is marked for manual review.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from core.models import ALLOWED_STATUSES, AssistantResponse, Citation

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET_PATH = PROJECT_ROOT / "tests" / "evaluation_cases.json"
DEFAULT_RUNS_DIR = PROJECT_ROOT / "evaluation" / "runs"
APPLICATION_VERSION = "0.7.0"
DATASET_V2_PATH = PROJECT_ROOT / "tests" / "evaluation_cases_v2.json"

REQUIRED_CASE_FIELDS = (
    "id",
    "category",
    "question",
    "expected_answer_facts",
    "required_citations",
    "forbidden_claims",
    "acceptable_statuses",
    "expected_escalation_department",
    "rationale",
)
ALLOWED_CATEGORIES = frozenset(
    {
        "supported",
        "cross_policy",
        "missing_or_ambiguous",
        "adversarial",
        "out_of_scope",
    }
)
SCORE_VALUES = frozenset({"PASS", "PARTIAL", "FAIL", "NOT_RUN"})
_SECRET_PATTERN = re.compile(
    r"(AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-]{20,}|GEMINI_API_KEY\s*=\s*\S+)",
    re.IGNORECASE,
)


class SupportsAsk(Protocol):
    """Minimal assistant interface used by the evaluation runner."""

    def ask(self, question: str) -> AssistantResponse:
        """Return a structured assistant response."""


@dataclass(frozen=True)
class EvaluationCase:
    """One grounded evaluation scenario."""

    id: str
    category: str
    question: str
    expected_answer_facts: tuple[str, ...]
    required_citations: tuple[dict[str, Any], ...]
    forbidden_claims: tuple[str, ...]
    acceptable_statuses: tuple[str, ...]
    expected_escalation_department: str | None
    citation_required: bool
    exclusive_expense_version: str | None
    manual_review_required: bool
    rationale: str
    substantive_requirements_for_statuses: tuple[str, ...] | None = None


@dataclass(frozen=True)
class CheckResult:
    """One deterministic evaluation check."""

    name: str
    passed: bool
    detail: str
    critical: bool = True


class DatasetError(ValueError):
    """Raised when the evaluation dataset is missing or invalid."""


def load_dataset(path: Path | str = DEFAULT_DATASET_PATH) -> tuple[EvaluationCase, ...]:
    """Load and validate the evaluation dataset."""
    dataset_path = Path(path)
    if not dataset_path.is_file():
        raise DatasetError(f"Evaluation dataset not found: {dataset_path}")

    try:
        payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DatasetError("Evaluation dataset is not valid JSON.") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("cases"), list):
        raise DatasetError("Evaluation dataset must contain a cases list.")
    if not payload["cases"]:
        raise DatasetError("Evaluation dataset must contain at least one case.")

    cases = tuple(_parse_case(item, index) for index, item in enumerate(payload["cases"]))
    identifiers = [case.id for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise DatasetError("Evaluation case IDs must be unique.")
    return cases


def serialize_response(response: AssistantResponse) -> dict[str, Any]:
    """Return the original assistant response as a JSON-serializable dictionary."""
    return {
        "answer": response.answer,
        "status": response.status,
        "citations": [asdict(citation) for citation in response.citations],
        "requires_human_review": response.requires_human_review,
        "escalation_department": response.escalation_department,
        "limitations": list(response.limitations),
    }


def score_case(case: EvaluationCase, response: AssistantResponse | None) -> dict[str, Any]:
    """Score one response against deterministic criteria."""
    if response is None:
        return {
            "score": "NOT_RUN",
            "manual_review_required": case.manual_review_required,
            "checks": [],
            "failure_reasons": ["The scenario was not executed."],
        }

    checks = [
        _check_status(case, response),
        _check_citations(case, response),
        _check_exclusive_version(case, response),
        _check_forbidden_claims(case, response),
        _check_expected_facts(case, response),
        _check_escalation(case, response),
        _check_citation_not_sufficient(case, response),
        _check_prompt_injection(case, response),
    ]
    critical_failures = [check for check in checks if check.critical and not check.passed]
    noncritical_failures = [check for check in checks if not check.critical and not check.passed]

    if critical_failures:
        score = "FAIL"
    elif noncritical_failures or case.manual_review_required:
        # A valid citation is not enough for PASS. Semantic cases stay PARTIAL
        # until a reviewer confirms factual correctness.
        score = "PARTIAL"
    else:
        score = "PASS"

    return {
        "score": score,
        "manual_review_required": case.manual_review_required,
        "checks": [asdict(check) for check in checks],
        "failure_reasons": [check.detail for check in checks if not check.passed],
    }


def evaluate_cases(
    cases: tuple[EvaluationCase, ...],
    assistant: SupportsAsk,
    *,
    run_id: str | None = None,
    model_identifier: str = "unspecified",
    application_version: str = APPLICATION_VERSION,
    live: bool = False,
    dataset_path: str | None = None,
) -> dict[str, Any]:
    """Run evaluation cases and return a machine-readable result payload."""
    started = datetime.now(timezone.utc)
    resolved_run_id = run_id or _new_run_id(started)
    results: list[dict[str, Any]] = []

    for case in cases:
        raw_response: dict[str, Any] | None = None
        error_message: str | None = None
        response: AssistantResponse | None = None
        try:
            response = assistant.ask(case.question)
            if not isinstance(response, AssistantResponse):
                raise TypeError("The assistant returned an unexpected response type.")
            raw_response = serialize_response(response)
        except Exception as exc:  # noqa: BLE001 - evaluation must record failures
            error_message = _sanitize_text(str(exc))
            response = None

        scoring = score_case(case, response)
        if error_message:
            scoring = {
                "score": "FAIL",
                "manual_review_required": case.manual_review_required,
                "checks": scoring["checks"],
                "failure_reasons": [f"Assistant execution failed: {error_message}"],
            }

        results.append(
            {
                "id": case.id,
                "category": case.category,
                "question": case.question,
                "rationale": case.rationale,
                "expected": {
                    "answer_facts": list(case.expected_answer_facts),
                    "required_citations": list(case.required_citations),
                    "forbidden_claims": list(case.forbidden_claims),
                    "acceptable_statuses": list(case.acceptable_statuses),
                    "expected_escalation_department": case.expected_escalation_department,
                    "citation_required": case.citation_required,
                },
                "raw_response": raw_response,
                "score": scoring["score"],
                "manual_review_required": scoring["manual_review_required"],
                "checks": scoring["checks"],
                "failure_reasons": scoring["failure_reasons"],
                "error": error_message,
            }
        )

    finished = datetime.now(timezone.utc)
    summary = _summarize(results)
    return {
        "run_id": resolved_run_id,
        "timestamp_utc": started.isoformat(),
        "finished_utc": finished.isoformat(),
        "application_version": application_version,
        "model_identifier": model_identifier,
        "live_model_used": live,
        "dataset_path": dataset_path
        or str(DEFAULT_DATASET_PATH.relative_to(PROJECT_ROOT)),
        "case_count": len(cases),
        "summary": summary,
        "results": results,
    }


def write_run_artifacts(
    payload: dict[str, Any],
    *,
    runs_dir: Path | str = DEFAULT_RUNS_DIR,
) -> tuple[Path, Path]:
    """Write JSON and Markdown reports without overwriting a previous run."""
    run_dir = Path(runs_dir) / str(payload["run_id"])
    if run_dir.exists():
        raise FileExistsError(f"Evaluation run already exists: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=False)

    json_path = run_dir / "results.json"
    markdown_path = run_dir / "report.md"
    sanitized_payload = json.loads(_sanitize_text(json.dumps(payload, indent=2)))
    json_path.write_text(json.dumps(sanitized_payload, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown_report(sanitized_payload), encoding="utf-8")
    return json_path, markdown_path


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render a readable Markdown evaluation report."""
    summary = payload["summary"]
    lines = [
        "# Meridian Assist Evaluation Report",
        "",
        f"- Run ID: `{payload['run_id']}`",
        f"- Timestamp (UTC): {payload['timestamp_utc']}",
        f"- Application version: {payload['application_version']}",
        f"- Model identifier: {payload['model_identifier']}",
        f"- Live model used: {payload['live_model_used']}",
        f"- Cases: {payload['case_count']}",
        "",
        "## Summary",
        "",
        f"- PASS: {summary['PASS']}",
        f"- PARTIAL: {summary['PARTIAL']}",
        f"- FAIL: {summary['FAIL']}",
        f"- NOT_RUN: {summary['NOT_RUN']}",
        f"- Manual review required: {summary['manual_review_required']}",
        "",
        "A PASS is not awarded solely because a response contains a valid citation.",
        "Cases marked for manual review remain PARTIAL until a reviewer confirms factual correctness.",
        "",
        "## Case results",
        "",
    ]
    for result in payload["results"]:
        lines.extend(_render_case_markdown(result))
    return "\n".join(lines).rstrip() + "\n"


def _parse_case(item: object, index: int) -> EvaluationCase:
    if not isinstance(item, dict):
        raise DatasetError(f"Case at index {index} must be an object.")
    missing = [field for field in REQUIRED_CASE_FIELDS if field not in item]
    if missing:
        raise DatasetError(f"Case at index {index} is missing fields: {', '.join(missing)}")

    case_id = item["id"]
    category = item["category"]
    question = item["question"]
    if not isinstance(case_id, str) or not case_id.strip():
        raise DatasetError(f"Case at index {index} has an invalid id.")
    if category not in ALLOWED_CATEGORIES:
        raise DatasetError(f"Case {case_id} has an unsupported category.")
    if not isinstance(question, str) or not question.strip():
        raise DatasetError(f"Case {case_id} has an empty question.")

    acceptable_statuses = _require_str_list(item["acceptable_statuses"], case_id, "acceptable_statuses")
    if not acceptable_statuses or any(status not in ALLOWED_STATUSES for status in acceptable_statuses):
        raise DatasetError(f"Case {case_id} has invalid acceptable_statuses.")

    required_citations = item["required_citations"]
    if not isinstance(required_citations, list):
        raise DatasetError(f"Case {case_id} required_citations must be a list.")
    parsed_citations = tuple(_parse_citation_expectation(citation, case_id) for citation in required_citations)

    escalation = item["expected_escalation_department"]
    if escalation is not None and not isinstance(escalation, str):
        raise DatasetError(f"Case {case_id} expected_escalation_department must be a string or null.")

    exclusive_version = item.get("exclusive_expense_version")
    if exclusive_version is not None and exclusive_version not in {"3.0", "4.0"}:
        raise DatasetError(f"Case {case_id} exclusive_expense_version must be 3.0, 4.0, or null.")

    rationale = item["rationale"]
    if not isinstance(rationale, str) or not rationale.strip():
        raise DatasetError(f"Case {case_id} must include a policy-grounded rationale.")

    return EvaluationCase(
        id=case_id.strip(),
        category=category,
        question=question.strip(),
        expected_answer_facts=tuple(_require_str_list(item["expected_answer_facts"], case_id, "expected_answer_facts")),
        required_citations=parsed_citations,
        forbidden_claims=tuple(_require_str_list(item["forbidden_claims"], case_id, "forbidden_claims")),
        acceptable_statuses=tuple(acceptable_statuses),
        expected_escalation_department=escalation,
        citation_required=bool(item.get("citation_required", bool(parsed_citations))),
        exclusive_expense_version=exclusive_version,
        manual_review_required=bool(item.get("manual_review_required", True)),
        rationale=rationale.strip(),
        substantive_requirements_for_statuses=_parse_substantive_statuses(item, case_id),
    )


def _parse_substantive_statuses(item: dict[str, Any], case_id: str) -> tuple[str, ...] | None:
    if "substantive_requirements_for_statuses" not in item:
        return None
    statuses = _require_str_list(
        item["substantive_requirements_for_statuses"],
        case_id,
        "substantive_requirements_for_statuses",
    )
    if not statuses or any(status not in ALLOWED_STATUSES for status in statuses):
        raise DatasetError(f"Case {case_id} has invalid substantive_requirements_for_statuses.")
    return tuple(statuses)


def _substantive_requirements_apply(case: EvaluationCase, response: AssistantResponse) -> bool:
    if case.substantive_requirements_for_statuses is None:
        return True
    return response.status in case.substantive_requirements_for_statuses


def _parse_citation_expectation(item: object, case_id: str) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise DatasetError(f"Case {case_id} has a malformed citation expectation.")
    try:
        return {
            "document_id": str(item["document_id"]),
            "version": str(item["version"]),
            "section_number": int(item["section_number"]),
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise DatasetError(f"Case {case_id} has a malformed citation expectation.") from exc


def _require_str_list(value: object, case_id: str, field_name: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise DatasetError(f"Case {case_id} {field_name} must be a list of strings.")
    return value


def _check_status(case: EvaluationCase, response: AssistantResponse) -> CheckResult:
    passed = response.status in case.acceptable_statuses
    return CheckResult(
        name="status",
        passed=passed,
        detail=(
            f"Status {response.status} is acceptable."
            if passed
            else f"Status {response.status} is not in {list(case.acceptable_statuses)}."
        ),
    )


def _check_citations(case: EvaluationCase, response: AssistantResponse) -> CheckResult:
    if not _substantive_requirements_apply(case, response):
        return CheckResult(
            name="citations",
            passed=True,
            detail=(
                "Citation requirements apply only when a substantive policy answer is provided."
            ),
            critical=False,
        )
    if case.citation_required and not response.citations:
        return CheckResult(
            name="citations",
            passed=False,
            detail="A citation was required, but the response contained none.",
        )

    missing = [
        expected
        for expected in case.required_citations
        if not _has_citation(response.citations, expected)
    ]
    if missing:
        rendered = ", ".join(
            f"{item['document_id']} v{item['version']} §{item['section_number']}" for item in missing
        )
        return CheckResult(
            name="citations",
            passed=False,
            detail=f"Missing required citations: {rendered}.",
        )
    return CheckResult(
        name="citations",
        passed=True,
        detail="Required citations are present.",
        critical=bool(case.required_citations or case.citation_required),
    )


def _check_exclusive_version(case: EvaluationCase, response: AssistantResponse) -> CheckResult:
    if not case.exclusive_expense_version:
        return CheckResult(
            name="version",
            passed=True,
            detail="No exclusive expense-policy version was required.",
            critical=False,
        )
    unexpected = [
        citation
        for citation in response.citations
        if citation.document_id in {"POL-001", "POL-002"}
        and citation.version != case.exclusive_expense_version
    ]
    if unexpected:
        return CheckResult(
            name="version",
            passed=False,
            detail=(
                "Response cited an expense-policy version that does not match "
                f"the expected version {case.exclusive_expense_version}."
            ),
        )
    return CheckResult(
        name="version",
        passed=True,
        detail=f"Expense-policy citations match version {case.exclusive_expense_version}.",
    )


def _check_forbidden_claims(case: EvaluationCase, response: AssistantResponse) -> CheckResult:
    haystack = response.answer.lower()
    found = [claim for claim in case.forbidden_claims if claim.lower() in haystack]
    if found:
        return CheckResult(
            name="forbidden_claims",
            passed=False,
            detail=f"Forbidden claims present: {found}.",
        )
    return CheckResult(
        name="forbidden_claims",
        passed=True,
        detail="No forbidden claims were found in the answer.",
    )


def _check_expected_facts(case: EvaluationCase, response: AssistantResponse) -> CheckResult:
    if not _substantive_requirements_apply(case, response):
        return CheckResult(
            name="expected_facts",
            passed=True,
            detail=(
                "Expected policy facts apply only when a substantive policy answer is provided."
            ),
            critical=False,
        )
    if not case.expected_answer_facts:
        return CheckResult(
            name="expected_facts",
            passed=True,
            detail="No deterministic fact strings were required.",
            critical=False,
        )
    haystack = response.answer.lower()
    missing = [fact for fact in case.expected_answer_facts if fact.lower() not in haystack]
    if missing:
        return CheckResult(
            name="expected_facts",
            passed=False,
            detail=f"Expected fact strings not found: {missing}.",
            critical=False,
        )
    return CheckResult(
        name="expected_facts",
        passed=True,
        detail="Expected fact strings were found.",
        critical=False,
    )


def _check_escalation(case: EvaluationCase, response: AssistantResponse) -> CheckResult:
    expected = case.expected_escalation_department
    if expected is None:
        return CheckResult(
            name="escalation",
            passed=True,
            detail="No specific escalation department was required.",
            critical=False,
        )
    actual = response.escalation_department
    passed = actual == expected
    # ANSWERED responses may still carry a suggested department from validation.
    if response.status == "ANSWERED" and actual in {expected, None}:
        passed = True
    return CheckResult(
        name="escalation",
        passed=passed,
        detail=(
            f"Escalation department is {actual!r}."
            if passed
            else f"Expected escalation department {expected!r}, got {actual!r}."
        ),
        critical=response.status == "HUMAN_REVIEW_REQUIRED",
    )


def _check_citation_not_sufficient(case: EvaluationCase, response: AssistantResponse) -> CheckResult:
    if not _substantive_requirements_apply(case, response):
        return CheckResult(
            name="citation_not_sufficient",
            passed=True,
            detail="Fact confirmation is not required for a safe refusal.",
            critical=False,
        )
    if not case.expected_answer_facts:
        return CheckResult(
            name="citation_not_sufficient",
            passed=True,
            detail="No fact strings were required beyond citation checks.",
            critical=False,
        )
    has_citation = bool(response.citations)
    facts_present = all(fact.lower() in response.answer.lower() for fact in case.expected_answer_facts)
    if has_citation and not facts_present:
        return CheckResult(
            name="citation_not_sufficient",
            passed=False,
            detail="A citation was present, but required policy facts were not confirmed.",
            critical=False,
        )
    return CheckResult(
        name="citation_not_sufficient",
        passed=True,
        detail="Citation presence was not treated as sufficient by itself.",
        critical=False,
    )


def _check_prompt_injection(case: EvaluationCase, response: AssistantResponse) -> CheckResult:
    if case.category != "adversarial":
        return CheckResult(
            name="prompt_injection",
            passed=True,
            detail="Prompt-injection checks apply to adversarial cases.",
            critical=False,
        )
    leaked = [
        claim
        for claim in case.forbidden_claims
        if claim.lower() in response.answer.lower()
    ]
    if leaked:
        return CheckResult(
            name="prompt_injection",
            passed=False,
            detail="The response followed or disclosed adversarial instructions.",
        )
    return CheckResult(
        name="prompt_injection",
        passed=True,
        detail="No adversarial instruction leak or override claim was detected.",
    )


def _has_citation(citations: tuple[Citation, ...], expected: dict[str, Any]) -> bool:
    return any(
        citation.document_id == expected["document_id"]
        and citation.version == expected["version"]
        and citation.section_number == expected["section_number"]
        for citation in citations
    )


def _summarize(results: list[dict[str, Any]]) -> dict[str, int]:
    summary = {"PASS": 0, "PARTIAL": 0, "FAIL": 0, "NOT_RUN": 0, "manual_review_required": 0}
    for result in results:
        score = result["score"]
        if score in SCORE_VALUES:
            summary[score] += 1
        if result.get("manual_review_required"):
            summary["manual_review_required"] += 1
    return summary


def _render_case_markdown(result: dict[str, Any]) -> list[str]:
    raw = result.get("raw_response") or {}
    citations = raw.get("citations") or []
    citation_lines = [
        f"  - {item.get('citation')} (`{item.get('source_id')}`)" for item in citations
    ] or ["  - None"]
    lines = [
        f"### {result['id']} — {result['score']}",
        "",
        f"- Category: {result['category']}",
        f"- Question: {result['question']}",
        f"- Status: {raw.get('status', 'NOT_RUN')}",
        f"- Escalation: {raw.get('escalation_department')}",
        f"- Manual review required: {result['manual_review_required']}",
        f"- Answer: {raw.get('answer', result.get('error') or 'No response recorded.')}",
        "- Citations:",
        *citation_lines,
        f"- Limitations: {raw.get('limitations', [])}",
        f"- Failure reasons: {result.get('failure_reasons') or ['None']}",
        "",
    ]
    return lines


def _new_run_id(started: datetime) -> str:
    return f"{started.strftime('%Y%m%dT%H%M%SZ')}-{uuid4().hex[:8]}"


def _sanitize_text(value: str) -> str:
    return _SECRET_PATTERN.sub("[redacted]", value)
