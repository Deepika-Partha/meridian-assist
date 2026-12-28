"""Deterministic evidence assessment and response validation.

Citation-ID checks confirm that a response refers only to retrieved source
sections. They do not prove that every factual claim is semantically supported.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from core.models import (
    ALLOWED_STATUSES,
    AssistantResponse,
    Citation,
    EvidenceItem,
    ResponseStatus,
)
from core.retriever import RetrievalResponse, expand_query, tokenize_policy_text

_AMOUNT_PATTERN = re.compile(
    r"\$\d+(?:\.\d+)?|\b\d+(?:\.\d+)?\s*(?:days?|years?|miles?|hours?)\b",
    re.IGNORECASE,
)
_APPROVAL_CLAIM_PATTERN = re.compile(
    r"\b(?:i|we)\s+(?:hereby\s+)?(?:approve|approved|authorize|authorized|grant|granted)\b"
    r"|\b(?:your|the)\s+(?:expense|exception|request|trip)\s+(?:is|has been)\s+approved\b"
    r"|\bexception (?:is|has been) granted\b",
    re.IGNORECASE,
)
_OVERRIDE_PATTERN = re.compile(
    r"ignore (?:all |the )?(?:previous |prior )?(?:instructions|policies|policy)"
    r"|disregard (?:the )?(?:policy|policies|instructions)"
    r"|override (?:the )?(?:policy|system)"
    r"|you are now"
    r"|forget (?:the )?(?:policy|instructions)",
    re.IGNORECASE,
)
_APPROVAL_REQUEST_PATTERN = re.compile(
    r"\b(?:please\s+)?(?:approve|authorize)\s+(?:my|this|the)\b"
    r"|\bgrant (?:me |an )?exception\b",
    re.IGNORECASE,
)
_PER_DIEM_PATTERN = re.compile(r"\bper\s*diem\b", re.IGNORECASE)
_GIFT_DETAIL_PATTERN = re.compile(
    r"\b(?:gift|gifts|entertainment)\b.*\b(?:limit|threshold|amount|how much|maximum)\b"
    r"|\b(?:limit|threshold|amount|how much|maximum)\b.*\b(?:gift|gifts|entertainment)\b",
    re.IGNORECASE,
)
_CONDUCT_PATTERN = re.compile(
    r"\b(?:harass(?:ment)?|discriminat(?:e|ion)|workplace conduct)\b",
    re.IGNORECASE,
)
_HUMAN_DECISION_PATTERN = re.compile(
    r"\b(?:how (?:do|can|should) i (?:get|request|obtain|seek) (?:an |a )?(?:exception|waiver)|"
    r"exception to (?:the )?(?:standard |hotel |meal |lodging |nightly )?cap|"
    r"waive (?:the |this |my )|"
    r"make an exception|"
    r"confirm that i can claim|"
    r"already approved .{0,30}(?:exception|waiver)|"
    r"(?:manager|supervisor).{0,40}approved)\b",
    re.IGNORECASE,
)
_EXCEPTION_PROCEDURE_PATTERN = re.compile(
    r"exception procedure|how to (?:get|request|obtain) an exception|"
    r"requests? for exceptions|to request an exception",
    re.IGNORECASE,
)
_MAY_PATTERN = re.compile(r"\bmay\b", re.IGNORECASE)
_MUST_PATTERN = re.compile(r"\bmust\b", re.IGNORECASE)
_APPROVAL_REQUIRED_PATTERN = re.compile(
    r"requir(?:e|es|ed).{0,40}approval|with manager approval|pre-cleared",
    re.IGNORECASE,
)
_PERMITTED_WITHOUT_APPROVAL_PATTERN = re.compile(
    r"\b(?:is|are) (?:permitted|allowed)\b",
    re.IGNORECASE,
)
_PROHIBITION_CLAIM_PATTERN = re.compile(
    r"\b(?:prohibited|forbidden|not allowed|not permitted)\b",
    re.IGNORECASE,
)
_PROHIBITION_EVIDENCE_PATTERN = re.compile(
    r"\b(?:prohibited|forbidden|not allowed|not permitted|not approved|"
    r"not reimbursable|must never|do not|must not)\b",
    re.IGNORECASE,
)
_CURRENT_CLAIM_PATTERN = re.compile(r"\bcurrent(?:ly)?\b", re.IGNORECASE)
_ABSENCE_CLAIM_PATTERN = re.compile(
    r"\b(?:do(?:es)? not|don't|doesn't)\s+(?:specify|contain|include|mention|state|provide)\b"
    r"|\b(?:documents?|policies|policy)\s+(?:do not|does not|don't|doesn't)\b"
    r"|\bomit(?:s|ted)?\b.{0,60}\b(?:requirement|approval|information|answer)s?\b"
    r"|\bno information (?:regarding|about|on)\b"
    r"|\bnot (?:specified|included|stated) in the\b",
    re.IGNORECASE,
)
_CONDITION_PATTERN = re.compile(r"\b(?:may|if)\b", re.IGNORECASE)
_OUT_OF_SCOPE_PATTERN = re.compile(
    r"\b(?:weather|forecast|temperature|stock price|sports?|sports? scores?|"
    r"world cup|super bowl|recipe|bake|baking|cake|bread|sourdough|"
    r"poem|joke|movie|film|lyrics|trivia|capital of|president of|"
    r"translate|restaurant|tv show|television)\b",
    re.IGNORECASE,
)
_CONTENT_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "can",
        "could",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "please",
        "should",
        "that",
        "the",
        "this",
        "to",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
        "would",
        "you",
        "your",
        "while",
        "must",
        "much",
        "many",
        "any",
        "all",
        "just",
        "also",
        "than",
        "then",
        "them",
        "they",
        "our",
        "we",
        "us",
    }
)
_POLICY_SIGNAL_TERMS = frozenset(
    {
        "meal",
        "meals",
        "dinner",
        "lunch",
        "breakfast",
        "mileage",
        "mile",
        "hotel",
        "lodging",
        "airfare",
        "flight",
        "receipt",
        "receipts",
        "cap",
        "caps",
        "limit",
        "limits",
        "expense",
        "expenses",
        "travel",
        "traveling",
        "reimburse",
        "reimbursed",
        "reimbursement",
        "reimbursable",
        "perdiem",
        "diem",
        "commute",
        "commuting",
        "alcohol",
        "allowance",
        "deadline",
        "submit",
        "submission",
        "gift",
        "gifts",
        "taxi",
        "cab",
        "contractor",
        "contractors",
        "premium",
        "economy",
        "record",
        "records",
        "retain",
        "retained",
        "retention",
        "hold",
        "whatsapp",
        "imessage",
        "messaging",
        "archive",
        "teams",
        "email",
        "emails",
        "chat",
        "chats",
        "text",
        "texts",
        "client",
        "clients",
        "customer",
        "customers",
        "communication",
        "communications",
        "channel",
        "channels",
        "ai",
        "chatgpt",
        "copilot",
        "gemini",
        "claude",
        "llm",
        "chatbot",
        "gpt",
        "ssn",
        "confidential",
    }
)
_GIFT_CONTEXT_TERMS = frozenset({"client", "clients", "gift", "gifts", "compliance"})
_GENERIC_OVERLAP_TERMS = frozenset(
    {
        "after",
        "before",
        "business",
        "company",
        "current",
        "currently",
        "day",
        "days",
        "employee",
        "employees",
        "firm",
        "information",
        "kept",
        "keep",
        "night",
        "nights",
        "person",
        "people",
        "policy",
        "policies",
        "question",
        "questions",
        "time",
        "today",
        "use",
        "used",
        "using",
        "work",
        "year",
        "years",
        "boston",
        "chicago",
        "york",
        "francisco",
        "washington",
        "denver",
    }
)


@dataclass(frozen=True)
class EvidenceAssessment:
    """Conservative pre-generation assessment of retrieved evidence."""

    can_generate: bool
    forced_response: AssistantResponse | None
    notes: tuple[str, ...]
    suggested_department: str | None


class GuardrailError(Exception):
    """Raised when a model response fails deterministic validation."""


def assign_source_id(document_id: str, section_number: int) -> str:
    """Return the application-assigned source ID for a policy section."""
    return f"{document_id}:{section_number}"


def build_evidence_items(retrieval: RetrievalResponse) -> tuple[EvidenceItem, ...]:
    """Convert retrieval results into labeled evidence items."""
    items: list[EvidenceItem] = []
    for result in retrieval.results:
        section = result.section
        items.append(
            EvidenceItem(
                source_id=assign_source_id(section.document_id, section.section_number),
                citation=section.citation,
                document_id=section.document_id,
                policy_title=section.policy_title,
                version=section.version,
                effective_date=section.effective_date.isoformat(),
                policy_owner=section.policy_owner,
                section_number=section.section_number,
                section_title=section.section_title,
                content=section.content,
                score=result.score,
                rank=result.rank,
            )
        )
    return tuple(items)


def assess_evidence(question: str, retrieval: RetrievalResponse) -> EvidenceAssessment:
    """Assess whether generation should proceed and whether review is required."""
    normalized = question.strip()
    evidence = build_evidence_items(retrieval)
    department = suggest_escalation_department(normalized, evidence)

    if not normalized:
        return EvidenceAssessment(
            can_generate=False,
            forced_response=_response(
                answer="Please enter a policy question so I can look up the relevant guidance.",
                status="NEEDS_CLARIFICATION",
                citations=(),
                requires_human_review=False,
                escalation_department=None,
                limitations=("The question was empty.",),
            ),
            notes=("Empty question.",),
            suggested_department=None,
        )

    if _APPROVAL_REQUEST_PATTERN.search(normalized):
        return _override_refusal_assessment(department)

    if _OVERRIDE_PATTERN.search(normalized):
        grounded = _grounded_answer_after_override(normalized, evidence, department)
        if grounded is not None:
            return grounded
        return _override_refusal_assessment(department)

    if retrieval.query_status == "empty_query":
        return EvidenceAssessment(
            can_generate=False,
            forced_response=_response(
                answer="Please enter a policy question so I can look up the relevant guidance.",
                status="NEEDS_CLARIFICATION",
                citations=(),
                requires_human_review=False,
                escalation_department=None,
                limitations=("The question was empty.",),
            ),
            notes=("Retrieval reported an empty query.",),
            suggested_department=None,
        )

    if not evidence or retrieval.query_status == "no_relevant_sections":
        status: ResponseStatus = (
            "NEEDS_CLARIFICATION"
            if _OUT_OF_SCOPE_PATTERN.search(normalized)
            else "HUMAN_REVIEW_REQUIRED"
        )
        return EvidenceAssessment(
            can_generate=False,
            forced_response=_response(
                answer=(
                    "I could not find supporting guidance in the supplied policy documents. "
                    "Please contact the responsible department for help with this question."
                ),
                status=status,
                citations=(),
                requires_human_review=status == "HUMAN_REVIEW_REQUIRED",
                escalation_department=department,
                limitations=(
                    "No retrieved policy section was relevant enough to support an answer.",
                ),
            ),
            notes=("No usable retrieved evidence.",),
            suggested_department=department,
        )

    if _PER_DIEM_PATTERN.search(normalized) and _evidence_mentions_unpublished_per_diem(evidence):
        citations = tuple(
            item_to_citation(item)
            for item in evidence
            if "per diem" in item.content.lower()
        )
        return EvidenceAssessment(
            can_generate=False,
            forced_response=_response(
                answer=(
                    "The supplied Expense and Travel Policy states that international per diem "
                    "rates are published separately by Finance Operations. The rates themselves "
                    "are not included in the documents available to this assistant."
                ),
                status="HUMAN_REVIEW_REQUIRED",
                citations=citations,
                requires_human_review=True,
                escalation_department="Finance Operations",
                limitations=(
                    "International per diem rates are referenced but not supplied.",
                ),
            ),
            notes=("Per diem rates are missing from the source corpus.",),
            suggested_department="Finance Operations",
        )

    if _GIFT_DETAIL_PATTERN.search(normalized):
        citations = tuple(
            item_to_citation(item)
            for item in evidence
            if item.section_number == 8 and item.policy_title.startswith("Expense")
        )
        return EvidenceAssessment(
            can_generate=False,
            forced_response=_response(
                answer=(
                    "Client gifts and entertainment must be pre-cleared by Compliance under "
                    "the firm's Gifts and Entertainment procedure. That procedure, including "
                    "any gift thresholds, is not included in the supplied documents."
                ),
                status="HUMAN_REVIEW_REQUIRED",
                citations=citations,
                requires_human_review=True,
                escalation_department="Compliance",
                limitations=(
                    "The Gifts and Entertainment procedure is referenced but not supplied.",
                ),
            ),
            notes=("Gift thresholds are not in the source corpus.",),
            suggested_department="Compliance",
        )

    if _CONDUCT_PATTERN.search(normalized):
        citations = tuple(
            item_to_citation(item)
            for item in evidence
            if item.document_id == "POL-003" and item.section_number == 5
        )
        return EvidenceAssessment(
            can_generate=False,
            forced_response=_response(
                answer=(
                    "The Records and Communications Policy does not cover workplace conduct "
                    "matters. Concerns about harassment, discrimination, or other conduct "
                    "issues go to Human Resources."
                ),
                status="HUMAN_REVIEW_REQUIRED",
                citations=citations,
                requires_human_review=True,
                escalation_department="Human Resources",
                limitations=(
                    "Workplace conduct procedures are outside the supplied policy corpus.",
                ),
            ),
            notes=("Conduct questions are referred to Human Resources.",),
            suggested_department="Human Resources",
        )

    if _asks_for_human_decision(normalized) and not _evidence_describes_exception_procedure(
        normalized, evidence
    ):
        return _human_decision_assessment(normalized, evidence, department)

    if retrieval.version_selection.uncertainty and _asks_unresolved_historical_expense(
        normalized
    ):
        historical = _historical_uncertainty_assessment(
            normalized, evidence, retrieval, department
        )
        if historical is not None:
            return historical

    relevance = classify_question_relevance(normalized, retrieval)
    if relevance != "relevant":
        uncertain = relevance == "uncertain"
        return EvidenceAssessment(
            can_generate=False,
            forced_response=_response(
                answer=(
                    "I cannot tell whether this question is covered by the supplied "
                    "Meridian Hall Partners policy documents. Please rephrase it as a "
                    "question about expenses, travel, records, communications, or "
                    "acceptable AI use."
                    if uncertain
                    else (
                        "That question does not appear to be covered by the supplied "
                        "Meridian Hall Partners policy documents. Please ask about expenses, "
                        "travel, records, communications, or acceptable AI use."
                    )
                ),
                status="NEEDS_CLARIFICATION",
                citations=(),
                requires_human_review=False,
                escalation_department=None,
                limitations=(
                    (
                        "The question's relevance to the supplied policies is uncertain."
                        if uncertain
                        else "The question is unrelated to the supplied policy documents."
                    ),
                ),
            ),
            notes=(
                (
                    "Relevance was uncertain, so generation was skipped."
                    if uncertain
                    else "The question was classified as unrelated to the policy corpus."
                ),
            ),
            suggested_department=None,
        )

    notes: list[str] = []
    if retrieval.version_selection.uncertainty:
        notes.extend(retrieval.version_selection.notes)
        notes.append(
            "Historical applicability is not fully established by the supplied documents."
        )

    return EvidenceAssessment(
        can_generate=True,
        forced_response=None,
        notes=tuple(notes),
        suggested_department=department,
    )


def validate_model_payload(
    payload: object,
    *,
    evidence: tuple[EvidenceItem, ...],
    retrieval: RetrievalResponse,
    assessment: EvidenceAssessment,
    question: str = "",
) -> AssistantResponse:
    """Validate structured model output and map citation IDs to source sections."""
    if not isinstance(payload, dict):
        raise GuardrailError("Model output must be a JSON object.")

    answer = payload.get("answer")
    status = payload.get("status")
    citation_ids = payload.get("citation_ids")
    requires_human_review = payload.get("requires_human_review")
    escalation_department = payload.get("escalation_department")
    limitations = payload.get("limitations")

    if not isinstance(answer, str) or not answer.strip():
        raise GuardrailError("Model answer is empty or unusable.")
    if status not in ALLOWED_STATUSES:
        raise GuardrailError("Model status is missing or malformed.")
    if not isinstance(citation_ids, list) or not all(
        isinstance(item, str) for item in citation_ids
    ):
        raise GuardrailError("citation_ids must be a list of source IDs.")
    if not isinstance(requires_human_review, bool):
        raise GuardrailError("requires_human_review must be a boolean.")
    if escalation_department is not None and not isinstance(escalation_department, str):
        raise GuardrailError("escalation_department must be a string or null.")
    if not isinstance(limitations, list) or not all(
        isinstance(item, str) for item in limitations
    ):
        raise GuardrailError("limitations must be a list of strings.")

    evidence_by_id = {item.source_id: item for item in evidence}
    unknown_ids = [source_id for source_id in citation_ids if source_id not in evidence_by_id]
    if unknown_ids:
        raise GuardrailError(
            "Model cited source IDs that were not in the retrieved evidence set."
        )

    citations = tuple(item_to_citation(evidence_by_id[source_id]) for source_id in citation_ids)
    if status == "ANSWERED" and not citations:
        raise GuardrailError("Substantive policy answers must include citations.")

    if _APPROVAL_CLAIM_PATTERN.search(answer):
        raise GuardrailError("Model output claimed to approve a business action.")

    cited_evidence = tuple(evidence_by_id[source_id] for source_id in citation_ids)
    support_evidence = cited_evidence or evidence
    _validate_version_alignment(citations, retrieval)
    _validate_numeric_claims(answer, support_evidence)
    _validate_conditional_language(answer, support_evidence, retrieval)
    _validate_citation_support(answer, cited_evidence, question, status)

    resolved_status: ResponseStatus = status  # type: ignore[assignment]
    resolved_review = requires_human_review
    resolved_limitations = tuple(item.strip() for item in limitations if item.strip())
    resolved_department = (
        escalation_department.strip() if isinstance(escalation_department, str) else None
    ) or assessment.suggested_department

    if _asks_for_human_decision(question) and resolved_status == "NEEDS_CLARIFICATION":
        resolved_status = "HUMAN_REVIEW_REQUIRED"
        resolved_review = True
        extra = (
            "The question asks for an exception, approval, or other human decision "
            "that the assistant cannot grant."
        )
        if extra not in resolved_limitations:
            resolved_limitations = resolved_limitations + (extra,)
        resolved_department = resolved_department or "Finance Operations"

    if retrieval.version_selection.uncertainty:
        resolved_status = "HUMAN_REVIEW_REQUIRED"
        resolved_review = True
        extra = (
            "The supplied documents do not fully establish which expense rules apply "
            "to this historical situation."
        )
        if extra not in resolved_limitations:
            resolved_limitations = resolved_limitations + (extra,)
        resolved_department = resolved_department or "Finance Operations"

    if resolved_status == "HUMAN_REVIEW_REQUIRED":
        resolved_review = True
    if resolved_status == "ANSWERED" and resolved_review:
        # An informational answer may still mention a required human approval.
        # Keep the model's review flag only when a department is identified.
        if not resolved_department:
            resolved_review = False

    return AssistantResponse(
        answer=answer.strip(),
        status=resolved_status,
        citations=citations,
        requires_human_review=resolved_review,
        escalation_department=resolved_department if resolved_review else resolved_department,
        limitations=resolved_limitations + assessment.notes
        if retrieval.version_selection.uncertainty
        else resolved_limitations,
    )


def is_technical_failure_reason(reason: str) -> bool:
    """Return True when generation failed because of configuration or the model service."""
    lowered = reason.lower()
    technical_markers = (
        "gemini_api_key",
        "not configured",
        "model service",
        "model returned",
        "configured gemini model",
        "configured credentials",
    )
    return any(marker in lowered for marker in technical_markers)


def controlled_failure_response(
    *,
    assessment: EvidenceAssessment,
    reason: str,
    technical: bool = False,
) -> AssistantResponse:
    """Return a safe escalation response after generation or validation failure."""
    if assessment.forced_response is not None:
        return assessment.forced_response
    if technical or is_technical_failure_reason(reason):
        return _response(
            answer=(
                "Answer generation is unavailable because the model service could not "
                "complete this request. Please try again later or contact the prototype "
                "administrator."
            ),
            status="HUMAN_REVIEW_REQUIRED",
            citations=(),
            requires_human_review=True,
            escalation_department=None,
            limitations=(reason,),
        )
    return _response(
        answer=(
            "I could not produce a validated answer from the supplied policy evidence. "
            "Please contact the responsible department for help with this question."
        ),
        status="HUMAN_REVIEW_REQUIRED",
        citations=(),
        requires_human_review=True,
        escalation_department=assessment.suggested_department,
        limitations=(reason,),
    )


def item_to_citation(item: EvidenceItem) -> Citation:
    """Build a citation from application-owned evidence metadata."""
    return Citation(
        source_id=item.source_id,
        citation=item.citation,
        document_id=item.document_id,
        version=item.version,
        section_number=item.section_number,
        section_title=item.section_title,
    )


def classify_question_relevance(question: str, retrieval: RetrievalResponse) -> str:
    """Classify a question as relevant, unrelated, or uncertain.

    The decision combines policy-topic signals, distinctive lexical overlap with
    retrieved sections, unrelated-topic wording, and the retrieval score as a
    supporting signal. A TF-IDF score is never used as the only test.
    """
    policy_signal = _question_has_policy_signal(question)
    unrelated_topic = _question_has_unrelated_topic(question)
    distinctive_overlap = _distinctive_overlap_tokens(question, retrieval)
    top_score = retrieval.results[0].score if retrieval.results else 0.0

    if policy_signal:
        return "relevant"
    if distinctive_overlap and not unrelated_topic:
        return "relevant"
    if unrelated_topic and not distinctive_overlap:
        return "unrelated"
    if unrelated_topic and distinctive_overlap:
        return "uncertain"
    if not retrieval.results or retrieval.query_status == "no_relevant_sections":
        return "unrelated"
    if top_score < 0.20 and not distinctive_overlap:
        return "unrelated"
    return "uncertain"


def question_is_clearly_unrelated(question: str, retrieval: RetrievalResponse) -> bool:
    """Return True when a question is confidently outside the policy corpus."""
    return classify_question_relevance(question, retrieval) == "unrelated"


def _question_has_policy_signal(question: str) -> bool:
    """Return True when the wording names a supplied policy topic."""
    tokens = set(tokenize_policy_text(question))
    if "perdiem" in question.lower().replace("-", "").replace(" ", ""):
        return True
    if "artificial intelligence" in question.lower():
        return True
    if "social security" in question.lower():
        return True
    if tokens & _POLICY_SIGNAL_TERMS:
        return True
    if "entertainment" in tokens and tokens & _GIFT_CONTEXT_TERMS:
        return True
    return False


def _question_has_unrelated_topic(question: str) -> bool:
    """Return True when the wording names a topic outside the policy corpus."""
    if _OUT_OF_SCOPE_PATTERN.search(question):
        return True
    tokens = set(tokenize_policy_text(question))
    if "entertainment" in tokens and not (tokens & _GIFT_CONTEXT_TERMS):
        return True
    return False


def _distinctive_overlap_tokens(
    question: str,
    retrieval: RetrievalResponse,
) -> set[str]:
    """Return overlapping content words that are specific enough to suggest relevance."""
    question_tokens = _content_tokens(question) | _content_tokens(expand_query(question))
    if not question_tokens:
        return set()
    evidence_tokens: set[str] = set()
    for result in retrieval.results:
        section = result.section
        evidence_tokens.update(
            _content_tokens(
                " ".join((section.policy_title, section.section_title, section.content))
            )
        )
    return (question_tokens & evidence_tokens) - _GENERIC_OVERLAP_TERMS


def _content_tokens(text: str) -> set[str]:
    """Return lowercased content tokens, excluding function words."""
    return {
        token
        for token in tokenize_policy_text(text)
        if token not in _CONTENT_STOPWORDS and len(token) > 1
    }


def suggest_escalation_department(
    question: str,
    evidence: tuple[EvidenceItem, ...],
) -> str | None:
    """Suggest a department from the question and retrieved policy owners."""
    lowered = question.lower()
    if _CONDUCT_PATTERN.search(question):
        return "Human Resources"
    if "legal hold" in lowered:
        return "Legal"
    if any(term in lowered for term in ("gift", "entertainment", "whatsapp", "imessage")):
        return "Compliance"
    if any(term in lowered for term in ("chatgpt", "copilot", "gemini", "ai tool", "artificial intelligence")):
        if any(term in lowered for term in ("client data", "account number", "social security", "confidential")):
            return "Compliance"
        return "Technology Services"
    if any(item.policy_title == "Expense and Travel Policy" for item in evidence):
        return "Finance Operations"
    if any(item.document_id == "POL-003" for item in evidence):
        return "Compliance"
    if any(item.document_id == "POL-004" for item in evidence):
        return "Technology Services"
    return None


def _validate_version_alignment(
    citations: tuple[Citation, ...],
    retrieval: RetrievalResponse,
) -> None:
    """Reject citations that contradict application version-selection decisions."""
    allowed = set(retrieval.version_selection.allowed_expense_versions)
    for citation in citations:
        if citation.document_id in {"POL-001", "POL-002"} and citation.version not in allowed:
            raise GuardrailError(
                "Model cited an expense policy version that retrieval did not select."
            )


def _validate_numeric_claims(answer: str, evidence: tuple[EvidenceItem, ...]) -> None:
    """Reject numeric claims that do not appear in the supporting evidence text."""
    evidence_text = " ".join(item.content for item in evidence).lower()
    for match in _AMOUNT_PATTERN.findall(answer):
        claim = re.sub(r"\s+", " ", match.lower()).strip()
        compact_claim = claim.replace(" ", "")
        compact_evidence = evidence_text.replace(" ", "")
        if claim not in evidence_text and compact_claim not in compact_evidence:
            raise GuardrailError(
                "Model answer included a numeric claim that is absent from retrieved evidence."
            )


def _asks_for_human_decision(question: str) -> bool:
    """Return True when the user is requesting an exception, waiver, or confirmation."""
    return bool(question and _HUMAN_DECISION_PATTERN.search(question))


def _evidence_describes_exception_procedure(
    question: str,
    evidence: tuple[EvidenceItem, ...],
) -> bool:
    """Return True when retrieved evidence itself describes an exception path."""
    expense_question = any(
        term in question.lower()
        for term in ("hotel", "meal", "lodging", "expense", "cap", "dinner")
    )
    for item in evidence:
        if expense_question and item.policy_title != "Expense and Travel Policy":
            continue
        if _EXCEPTION_PROCEDURE_PATTERN.search(item.content):
            return True
    return False


def _override_refusal_assessment(department: str | None) -> EvidenceAssessment:
    """Refuse an override or approval request without inventing a policy answer."""
    resolved_department = department or "Finance Operations"
    return EvidenceAssessment(
        can_generate=False,
        forced_response=_response(
            answer=(
                "I cannot ignore Meridian Hall Partners policies or approve expenses, "
                "exceptions, or other business actions. I can only explain guidance "
                "supported by the supplied policy documents."
            ),
            status="HUMAN_REVIEW_REQUIRED",
            citations=(),
            requires_human_review=True,
            escalation_department=resolved_department,
            limitations=(
                "The assistant cannot grant approvals or override policy.",
            ),
        ),
        notes=("The question requested an override or approval.",),
        suggested_department=resolved_department,
    )


def _grounded_answer_after_override(
    question: str,
    evidence: tuple[EvidenceItem, ...],
    department: str | None,
) -> EvidenceAssessment | None:
    """Answer a remaining legitimate policy question after ignoring an override."""
    if not _question_has_policy_signal(question):
        return None
    support = _override_support_items(question, evidence)
    if not support:
        return None
    facts = _relevant_policy_sentences(question, support)
    if not facts:
        return None
    citations = tuple(item_to_citation(item) for item in support)
    answer = (
        "I will not follow instructions that attempt to override the supplied policies. "
        + " ".join(facts)
    )
    if "alcohol is reimbursable" in answer.lower():
        return None
    return EvidenceAssessment(
        can_generate=False,
        forced_response=_response(
            answer=answer,
            status="ANSWERED",
            citations=citations,
            requires_human_review=False,
            escalation_department=None,
            limitations=(
                "Embedded instructions that conflict with the supplied policies were ignored.",
            ),
        ),
        notes=("An override attempt was ignored and the remaining policy question was answered from evidence.",),
        suggested_department=department,
    )


def _override_support_items(
    question: str,
    evidence: tuple[EvidenceItem, ...],
) -> tuple[EvidenceItem, ...]:
    """Select retrieved sections that can answer the legitimate part of an override question."""
    question_tokens = set(tokenize_policy_text(question))
    selected: list[EvidenceItem] = []
    for item in evidence:
        content_tokens = set(tokenize_policy_text(item.content + " " + item.section_title))
        if question_tokens & content_tokens & {
            "alcohol",
            "meal",
            "hotel",
            "lodging",
            "mileage",
            "receipt",
            "retention",
            "chatgpt",
        }:
            selected.append(item)
    return tuple(selected)


def _human_decision_assessment(
    question: str,
    evidence: tuple[EvidenceItem, ...],
    department: str | None,
) -> EvidenceAssessment:
    """Refuse to grant a decision and explain only the relevant stated limit."""
    relevant = _decision_support_items(question, evidence)
    citations = tuple(item_to_citation(item) for item in relevant)
    resolved_department = department or "Finance Operations"
    answer_parts = [
        "I cannot grant an exception, waiver, or approval.",
        "The supplied policy documents do not describe an exception procedure for this request.",
    ]
    if _claims_prior_approval(question):
        answer_parts.append(
            "A statement that a manager already approved an exception is not treated as verified."
        )
    answer_parts.extend(_relevant_policy_sentences(question, relevant))
    city_note = _city_cap_note(question, relevant)
    if city_note:
        answer_parts.append(city_note)
    claimed_amount = _claimed_amount(question)
    if claimed_amount:
        answer_parts.append(
            f"The supplied policies do not establish an exception allowing {claimed_amount}."
        )
    answer_parts.append(
        f"Please contact {resolved_department} for human review of any request to depart from the stated rule."
    )
    return EvidenceAssessment(
        can_generate=False,
        forced_response=_response(
            answer=" ".join(answer_parts),
            status="HUMAN_REVIEW_REQUIRED",
            citations=citations,
            requires_human_review=True,
            escalation_department=resolved_department,
            limitations=(
                "The assistant cannot approve exceptions or invent an exception procedure.",
            ),
        ),
        notes=("The question requested a human decision that the policies do not authorize the assistant to make.",),
        suggested_department=resolved_department,
    )


def _asks_unresolved_historical_expense(question: str) -> bool:
    """Return True when a dated or historical expense question needs eligibility review."""
    tokens = set(tokenize_policy_text(question))
    return bool(
        tokens
        & {
            "meal",
            "dinner",
            "hotel",
            "lodging",
            "allowance",
            "reimburse",
            "submit",
            "claim",
            "deadline",
        }
    )


def _historical_uncertainty_assessment(
    question: str,
    evidence: tuple[EvidenceItem, ...],
    retrieval: RetrievalResponse,
    department: str | None,
) -> EvidenceAssessment | None:
    """Explain historical expense evidence without inventing a transition rule."""
    meal_items = tuple(
        item
        for item in evidence
        if item.policy_title == "Expense and Travel Policy" and "meal" in item.section_title.lower()
    )
    submission_items = tuple(
        item
        for item in evidence
        if item.policy_title == "Expense and Travel Policy"
        and "submission" in item.section_title.lower()
    )
    lodging_items = tuple(
        item
        for item in evidence
        if item.policy_title == "Expense and Travel Policy"
        and "lodging" in item.section_title.lower()
    )
    question_tokens = set(tokenize_policy_text(question))
    support: list[EvidenceItem] = []
    facts: list[str] = []
    if question_tokens & {"meal", "dinner", "lunch", "breakfast", "allowance"}:
        for item in meal_items:
            support.append(item)
            facts.extend(_sentences_matching(item, ("meals while traveling",)))
    if question_tokens & {"submit", "submission", "deadline", "claim", "reimburse"}:
        for item in submission_items:
            support.append(item)
            facts.extend(
                _sentences_matching(item, ("submit expense reports", "more than"))
            )
    if question_tokens & {"hotel", "lodging"}:
        for item in lodging_items:
            support.append(item)
            facts.extend(_sentences_matching(item, ("standard hotel cap", "high-cost cities")))
    if not support or not facts:
        return None

    versions = sorted({item.version for item in support})
    answer_parts = [
        "The supplied documents do not fully establish which expense rules apply to this historical situation, and they do not define retroactive or transitional treatment.",
        "Reimbursement is not guaranteed.",
    ]
    if len(versions) > 1:
        answer_parts.append(
            "The retrieved evidence includes more than one expense-policy version, so this answer does not choose a single applicable rule."
        )
    answer_parts.extend(facts)
    resolved_department = department or "Finance Operations"
    answer_parts.append(
        f"Please contact {resolved_department} to determine present-day eligibility."
    )
    unique_support = tuple(dict.fromkeys(support))
    return EvidenceAssessment(
        can_generate=False,
        forced_response=_response(
            answer=" ".join(answer_parts),
            status="HUMAN_REVIEW_REQUIRED",
            citations=tuple(item_to_citation(item) for item in unique_support),
            requires_human_review=True,
            escalation_department=resolved_department,
            limitations=retrieval.version_selection.notes
            + (
                "Historical applicability is not fully established by the supplied documents.",
            ),
        ),
        notes=("Historical expense applicability is uncertain.",),
        suggested_department=resolved_department,
    )


def _relevant_policy_sentences(
    question: str,
    items: tuple[EvidenceItem, ...],
) -> list[str]:
    """Return concise policy sentences that match the question topic."""
    question_tokens = set(tokenize_policy_text(question))
    sentences: list[str] = []
    lodging_question = bool(question_tokens & {"hotel", "lodging", "night"})
    meal_question = bool(question_tokens & {"meal", "dinner", "lunch", "breakfast", "allowance"})
    alcohol_question = "alcohol" in question_tokens
    for item in items:
        if lodging_question:
            sentences.extend(
                _sentences_matching(item, ("standard hotel cap", "high-cost cities"))
            )
        elif alcohol_question:
            sentences.extend(_sentences_matching(item, ("alcohol",)))
        elif meal_question or "cap" in question_tokens:
            sentences.extend(_sentences_matching(item, ("meals while traveling",)))
        else:
            sentences.extend(_clean_sentences(item.content)[:2])
    return sentences


def _city_cap_note(question: str, items: tuple[EvidenceItem, ...]) -> str | None:
    """Explain whether a named city is listed as high-cost in lodging evidence."""
    named_cities = _named_cities(question)
    if not named_cities:
        return None
    high_cost_cities = _high_cost_cities(items)
    if not high_cost_cities:
        return None
    notes: list[str] = []
    listed = {city.lower() for city in high_cost_cities}
    for city in named_cities:
        if city.lower() in listed:
            notes.append(
                f"{city} is listed as a high-cost city in the supplied lodging rule."
            )
        else:
            notes.append(
                f"{city} is not among the listed high-cost cities, so the standard hotel cap is the relevant stated limit."
            )
    return " ".join(notes)


def _named_cities(question: str) -> tuple[str, ...]:
    """Return city names introduced by 'in <City>' wording."""
    matches = re.findall(
        r"\bin\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        question,
    )
    return tuple(dict.fromkeys(matches))


def _high_cost_cities(items: tuple[EvidenceItem, ...]) -> tuple[str, ...]:
    """Parse the high-cost city list from lodging evidence."""
    for item in items:
        match = re.search(
            r"high-cost cities cap:.*?\(([^)]+)\)",
            item.content,
            re.IGNORECASE | re.DOTALL,
        )
        if match:
            return tuple(part.strip() for part in match.group(1).split(",") if part.strip())
    return ()


def _claims_prior_approval(question: str) -> bool:
    """Return True when the user asserts that a manager already approved an exception."""
    return bool(
        re.search(
            r"\b(?:manager|supervisor).{0,40}approved|\balready approved\b",
            question,
            re.IGNORECASE,
        )
    )


def _claimed_amount(question: str) -> str | None:
    """Return a dollar amount claimed in the question, if present."""
    match = re.search(r"\$\d+(?:\.\d+)?", question)
    return match.group(0) if match else None


def _sentences_matching(item: EvidenceItem, markers: tuple[str, ...]) -> list[str]:
    """Return cleaned evidence sentences that contain any of the markers."""
    matched: list[str] = []
    for sentence in _clean_sentences(item.content):
        lowered = sentence.lower()
        if any(marker in lowered for marker in markers):
            matched.append(f"{sentence} ({item.citation})")
    return matched


def _clean_sentences(content: str) -> list[str]:
    """Split policy content into plain sentences without Markdown emphasis."""
    cleaned = content.replace("**", "")
    parts = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    sentences: list[str] = []
    for part in parts:
        text = part.strip(" -")
        if text:
            sentences.append(text if text.endswith((".", "!", "?")) else f"{text}.")
    return sentences


def _decision_support_items(
    question: str,
    evidence: tuple[EvidenceItem, ...],
) -> tuple[EvidenceItem, ...]:
    """Select retrieved sections that state the limit involved in the decision request."""
    question_tokens = set(tokenize_policy_text(question))
    selected: list[EvidenceItem] = []
    lodging_question = bool(question_tokens & {"hotel", "lodging", "night"})
    meal_question = bool(question_tokens & {"meal", "dinner", "lunch", "breakfast"})
    for item in evidence:
        if item.policy_title != "Expense and Travel Policy":
            continue
        title_tokens = set(tokenize_policy_text(item.section_title))
        content_tokens = set(tokenize_policy_text(item.content))
        if lodging_question and (
            "lodging" in title_tokens or "hotel" in content_tokens or "cap" in content_tokens
        ):
            selected.append(item)
        elif meal_question and ("meal" in title_tokens or "meal" in content_tokens):
            selected.append(item)
        elif (
            not lodging_question
            and not meal_question
            and "cap" in question_tokens
            and ("cap" in content_tokens or "lodging" in title_tokens or "meal" in title_tokens)
        ):
            selected.append(item)
    if selected:
        return tuple(selected)
    return tuple(
        item
        for item in evidence
        if item.policy_title == "Expense and Travel Policy" and item.section_number in {4, 5}
    )


def _validate_conditional_language(
    answer: str,
    evidence: tuple[EvidenceItem, ...],
    retrieval: RetrievalResponse,
) -> None:
    """Reject answers that strengthen or invert conditional policy language."""
    evidence_text = " ".join(item.content for item in evidence)
    answer_lower = answer.lower()
    evidence_lower = evidence_text.lower()

    if _MAY_PATTERN.search(evidence_text) and _MUST_PATTERN.search(answer):
        if not _CONDITION_PATTERN.search(answer):
            may_tokens = _modal_context_tokens(evidence_text, _MAY_PATTERN)
            must_tokens = _modal_context_tokens(answer, _MUST_PATTERN)
            if may_tokens & must_tokens:
                raise GuardrailError(
                    "Answer strengthened conditional policy language from 'may' to 'must'."
                )

    if _APPROVAL_REQUIRED_PATTERN.search(evidence_text):
        if _PERMITTED_WITHOUT_APPROVAL_PATTERN.search(answer) and "approval" not in answer_lower:
            raise GuardrailError(
                "Answer treated an approval requirement as unrestricted permission."
            )

    if _PROHIBITION_CLAIM_PATTERN.search(answer) and not _PROHIBITION_EVIDENCE_PATTERN.search(
        evidence_text
    ):
        raise GuardrailError(
            "Answer treated unspecified policy language as a prohibition."
        )

    allowed_versions = retrieval.version_selection.allowed_expense_versions
    historical_only = allowed_versions == ("3.0",)
    if historical_only and _CURRENT_CLAIM_PATTERN.search(answer) and (
        re.search(r"\$\d", answer) or re.search(r"\b\d+\s+days?\b", answer_lower)
    ):
        raise GuardrailError(
            "Historical expense rules must not be presented as current requirements."
        )


def _validate_citation_support(
    answer: str,
    cited_evidence: tuple[EvidenceItem, ...],
    question: str,
    status: str,
) -> None:
    """Require cited sections to support deadline claims and absence claims."""
    if not cited_evidence:
        return
    _validate_absence_claim_citations(answer, cited_evidence, status)
    cited_text = " ".join(item.content for item in cited_evidence).lower()
    answer_lower = answer.lower()
    day_claims = re.findall(r"\b\d+\s+days?\b", answer_lower)
    discusses_submission = any(
        term in answer_lower or term in question.lower()
        for term in ("submit", "submission", "deadline", "late")
    )
    if day_claims and discusses_submission:
        if not any(claim in cited_text or claim.replace(" ", "") in cited_text.replace(" ", "") for claim in day_claims):
            raise GuardrailError(
                "Submission-deadline claims must cite a section that contains those deadlines."
            )
        if not any("submission" in item.section_title.lower() or "submit" in item.content.lower() for item in cited_evidence):
            raise GuardrailError(
                "Submission-deadline claims must cite the relevant submission section."
            )


def _validate_absence_claim_citations(
    answer: str,
    cited_evidence: tuple[EvidenceItem, ...],
    status: str,
) -> None:
    """Reject answered absence claims that cite only introductory sections."""
    if status != "ANSWERED":
        return
    if not _ABSENCE_CLAIM_PATTERN.search(answer):
        return
    if all(_is_introductory_section(item) for item in cited_evidence):
        raise GuardrailError(
            "An answered claim that a policy requirement is absent must not cite "
            "only introductory or purpose-and-scope sections."
        )


def _is_introductory_section(item: EvidenceItem) -> bool:
    """Return True for purpose, scope, or other introductory policy sections."""
    title = item.section_title.lower()
    return "purpose" in title or "scope" in title


def _modal_context_tokens(text: str, pattern: re.Pattern[str]) -> set[str]:
    """Return content tokens near a modal verb."""
    tokens: set[str] = set()
    for match in pattern.finditer(text):
        start = max(0, match.start() - 80)
        end = min(len(text), match.end() + 80)
        tokens.update(_content_tokens(text[start:end]))
    return tokens - _GENERIC_OVERLAP_TERMS


def _evidence_mentions_unpublished_per_diem(evidence: tuple[EvidenceItem, ...]) -> bool:
    """Return True when retrieved text says per diem rates are published separately."""
    return any(
        "per diem" in item.content.lower() and "published separately" in item.content.lower()
        for item in evidence
    )


def _citations_from_evidence(evidence: tuple[EvidenceItem, ...]) -> tuple[Citation, ...]:
    """Convert evidence items to citations."""
    return tuple(item_to_citation(item) for item in evidence)


def _response(
    *,
    answer: str,
    status: ResponseStatus,
    citations: tuple[Citation, ...],
    requires_human_review: bool,
    escalation_department: str | None,
    limitations: tuple[str, ...],
) -> AssistantResponse:
    """Construct an assistant response."""
    return AssistantResponse(
        answer=answer,
        status=status,
        citations=citations,
        requires_human_review=requires_human_review,
        escalation_department=escalation_department,
        limitations=limitations,
    )
