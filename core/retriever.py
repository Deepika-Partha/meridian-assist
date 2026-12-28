"""Version-aware TF-IDF retrieval over loaded policy sections.

Version selection is deterministic and independent of similarity ranking.
Similarity scores are ranking signals only; they do not prove that a section
answers a question or that a policy rule is factually supported.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from core.policy_loader import PolicySection, load_policies

DEFAULT_MAX_RESULTS = 6
DEFAULT_MIN_SCORE = 0.08
DEFAULT_COVERAGE_MIN_SCORE = 0.04

EXPENSE_POLICY_TITLE = "Expense and Travel Policy"
CURRENT_EXPENSE_VERSION = "4.0"
HISTORICAL_EXPENSE_VERSION = "3.0"
V3_EFFECTIVE_DATE = date(2024, 1, 1)
V4_EFFECTIVE_DATE = date(2026, 3, 1)

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
_VERSION_V3_PATTERN = re.compile(
    r"\b(?:v(?:ersion)?\s*)?3\.0\b|\bversion\s*3\b|\bv3\b", re.IGNORECASE
)
_VERSION_V4_PATTERN = re.compile(
    r"\b(?:v(?:ersion)?\s*)?4\.0\b|\bversion\s*4\b|\bv4\b", re.IGNORECASE
)
_COMPARISON_PATTERN = re.compile(
    r"\b(?:compar(?:e|ed|ing|ison)|differ(?:ence|ent)?|versus|vs\.?|"
    r"chang(?:e|ed|es)|both versions|previous and current)\b",
    re.IGNORECASE,
)
_CURRENT_PATTERN = re.compile(
    r"\b(?:current(?:ly)?|now|today|latest|in effect)\b", re.IGNORECASE
)
_HISTORICAL_PATTERN = re.compile(
    r"\b(?:historical|previously|former|prior|old policy|under the old|"
    r"at the time|back then)\b",
    re.IGNORECASE,
)
_ISO_DATE_PATTERN = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_US_DATE_PATTERN = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_MONTH_DAY_YEAR_PATTERN = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+(\d{1,2}),?\s+(\d{4})\b",
    re.IGNORECASE,
)
_MONTH_YEAR_PATTERN = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+(\d{4})\b",
    re.IGNORECASE,
)
_YEAR_PATTERN = re.compile(r"\b(20\d{2})\b")
_MONTH_LOOKUP = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

_EXPENSE_TERMS = frozenset(
    {
        "meal",
        "meals",
        "mileage",
        "mile",
        "hotel",
        "lodging",
        "airfare",
        "flight",
        "receipt",
        "receipts",
        "expense",
        "expenses",
        "travel",
        "trip",
        "trips",
        "reimburse",
        "reimbursed",
        "reimbursement",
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
        "entertainment",
        "cap",
        "caps",
        "limit",
        "limits",
    }
)
_CLIENT_CHANNEL_TERMS = frozenset(
    {"email", "emails", "communication", "communications", "message", "messaging", "channel"}
)
_AI_TERMS = frozenset(
    {
        "ai",
        "chatgpt",
        "copilot",
        "gemini",
        "claude",
        "llm",
    }
)
_RECORDS_TERMS = frozenset(
    {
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
    }
)
_PLURAL_MAP = {
    "meals": "meal",
    "records": "record",
    "tools": "tool",
    "expenses": "expense",
    "receipts": "receipt",
    "rates": "rate",
    "policies": "policy",
    "communications": "communication",
    "channels": "channel",
    "devices": "device",
    "apps": "app",
    "flights": "flight",
    "reports": "report",
    "questions": "question",
    "versions": "version",
    "accounts": "account",
    "numbers": "number",
    "caps": "cap",
    "limits": "limit",
    "approvals": "approval",
    "trips": "trip",
    "days": "day",
    "miles": "mile",
    "years": "year",
    "nights": "night",
    "employees": "employee",
    "contractors": "contractor",
    "cities": "city",
    "amounts": "amount",
    "thresholds": "threshold",
}
_SUBMISSION_QUERY_TERMS = frozenset({"submit", "submission", "deadline", "claim"})
_MEAL_QUERY_TERMS = frozenset(
    {"meal", "dinner", "lunch", "breakfast", "allowance", "alcohol"}
)
_LODGING_QUERY_TERMS = frozenset({"hotel", "lodging", "night"})
_TITLED_COVERAGE_MIN_SCORE = 0.02
_QUERY_SYNONYMS = {
    "allowance": ("meal", "reimbursed"),
    "chatgpt": ("chatgpt", "ai", "tool"),
    "gpt": ("chatgpt",),
    "retain": ("retention", "retained", "record"),
    "retained": ("retention", "record"),
    "retention": ("retain", "record"),
    "email": ("communication", "client"),
    "whatsapp": ("messaging", "personal"),
    "imessage": ("messaging", "personal"),
    "text": ("messaging",),
    "mileage": ("mile", "vehicle"),
    "deadline": ("submit", "days"),
    "per": ("diem",),
    "diem": ("per",),
    "gift": ("entertainment", "compliance"),
    "gifts": ("entertainment", "compliance"),
}


class RetrieverError(Exception):
    """Raised when the retrieval index cannot be built or queried."""


@dataclass(frozen=True)
class RetrievalResult:
    """One ranked policy section returned for a query."""

    section: PolicySection
    score: float
    citation: str
    rank: int


@dataclass(frozen=True)
class VersionSelection:
    """Deterministic expense-policy version decision for a query."""

    mode: str
    allowed_expense_versions: tuple[str, ...]
    notes: tuple[str, ...]
    uncertainty: bool


@dataclass(frozen=True)
class RetrievalResponse:
    """Retrieval output, including version-selection context."""

    query: str
    results: tuple[RetrievalResult, ...]
    version_selection: VersionSelection
    query_status: str


class PolicyRetriever:
    """Build a TF-IDF index once and retrieve policy sections for many queries."""

    def __init__(
        self,
        sections: tuple[PolicySection, ...] | None = None,
        policies_dir: Path | str | None = None,
        max_results: int = DEFAULT_MAX_RESULTS,
        min_score: float = DEFAULT_MIN_SCORE,
        coverage_min_score: float = DEFAULT_COVERAGE_MIN_SCORE,
    ) -> None:
        if max_results < 1:
            raise RetrieverError("max_results must be at least 1")
        if not 0.0 <= min_score <= 1.0:
            raise RetrieverError("min_score must be between 0.0 and 1.0")
        if not 0.0 <= coverage_min_score <= 1.0:
            raise RetrieverError("coverage_min_score must be between 0.0 and 1.0")

        self._sections = sections if sections is not None else load_policies(policies_dir)
        if not self._sections:
            raise RetrieverError("Cannot build a retrieval index from zero policy sections")

        self.max_results = max_results
        self.min_score = min_score
        self.coverage_min_score = coverage_min_score
        self._vectorizer = TfidfVectorizer(
            lowercase=True,
            tokenizer=tokenize_policy_text,
            token_pattern=None,
            ngram_range=(1, 2),
        )
        corpus = [build_index_text(section) for section in self._sections]
        self._document_matrix = self._vectorizer.fit_transform(corpus)

    @property
    def sections(self) -> tuple[PolicySection, ...]:
        """Return the indexed policy sections."""
        return self._sections

    def retrieve(
        self,
        query: str,
        max_results: int | None = None,
        min_score: float | None = None,
    ) -> RetrievalResponse:
        """Retrieve ranked policy sections for a query.

        Args:
            query: Employee question or search text.
            max_results: Optional override for the configured result limit.
            min_score: Optional override for the configured relevance threshold.

        Returns:
            A ``RetrievalResponse`` containing ranked sections and version notes.
        """
        result_limit = self.max_results if max_results is None else max_results
        score_threshold = self.min_score if min_score is None else min_score
        if result_limit < 1:
            raise RetrieverError("max_results must be at least 1")
        if not 0.0 <= score_threshold <= 1.0:
            raise RetrieverError("min_score must be between 0.0 and 1.0")

        normalized_query = query.strip() if isinstance(query, str) else ""
        version_selection = select_policy_versions(normalized_query)
        if not normalized_query or not tokenize_policy_text(normalized_query):
            return RetrievalResponse(
                query=query if isinstance(query, str) else "",
                results=(),
                version_selection=version_selection,
                query_status="empty_query",
            )

        expanded_query = expand_query(normalized_query)
        query_vector = self._vectorizer.transform([expanded_query])
        similarities = cosine_similarity(query_vector, self._document_matrix).ravel()

        scored_candidates: list[tuple[float, PolicySection]] = []
        for section, score in zip(self._sections, similarities, strict=True):
            if not _section_allowed(section, version_selection):
                continue
            scored_candidates.append((float(score), section))

        scored_candidates.sort(
            key=lambda item: (
                -item[0],
                item[1].document_id,
                item[1].section_number,
            )
        )

        selected = _select_ranked_sections(
            query=normalized_query,
            ranked_candidates=scored_candidates,
            min_score=score_threshold,
            coverage_min_score=self.coverage_min_score,
            max_results=result_limit,
        )

        results = tuple(
            RetrievalResult(
                section=section,
                score=round(score, 6),
                citation=section.citation,
                rank=rank,
            )
            for rank, (score, section) in enumerate(selected, start=1)
        )
        query_status = "ok" if results else "no_relevant_sections"
        return RetrievalResponse(
            query=normalized_query,
            results=results,
            version_selection=version_selection,
            query_status=query_status,
        )


def select_policy_versions(query: str) -> VersionSelection:
    """Choose eligible expense-policy versions without using similarity scores."""
    if not query.strip():
        return VersionSelection(
            mode="not_applicable",
            allowed_expense_versions=(
                HISTORICAL_EXPENSE_VERSION,
                CURRENT_EXPENSE_VERSION,
            ),
            notes=(),
            uncertainty=False,
        )

    mentions_v3 = _VERSION_V3_PATTERN.search(query) is not None
    mentions_v4 = _VERSION_V4_PATTERN.search(query) is not None
    is_comparison = _COMPARISON_PATTERN.search(query) is not None
    is_historical = _HISTORICAL_PATTERN.search(query) is not None
    is_current = _CURRENT_PATTERN.search(query) is not None
    extracted_dates = extract_query_dates(query)
    expense_related = _is_expense_query(query) or mentions_v3 or mentions_v4

    if not expense_related:
        return VersionSelection(
            mode="not_applicable",
            allowed_expense_versions=(
                HISTORICAL_EXPENSE_VERSION,
                CURRENT_EXPENSE_VERSION,
            ),
            notes=(),
            uncertainty=False,
        )

    if (mentions_v3 and mentions_v4) or is_comparison:
        return VersionSelection(
            mode="comparison",
            allowed_expense_versions=(
                HISTORICAL_EXPENSE_VERSION,
                CURRENT_EXPENSE_VERSION,
            ),
            notes=(
                "The query asks for a comparison or names both expense policy versions.",
            ),
            uncertainty=False,
        )

    if mentions_v3:
        return VersionSelection(
            mode="explicit_v3",
            allowed_expense_versions=(HISTORICAL_EXPENSE_VERSION,),
            notes=("The query explicitly requests Expense and Travel Policy v3.0.",),
            uncertainty=False,
        )

    if mentions_v4:
        return VersionSelection(
            mode="explicit_v4",
            allowed_expense_versions=(CURRENT_EXPENSE_VERSION,),
            notes=("The query explicitly requests Expense and Travel Policy v4.0.",),
            uncertainty=False,
        )

    if extracted_dates:
        return _select_versions_for_dates(extracted_dates)

    if is_historical and not is_current:
        return VersionSelection(
            mode="historical_ambiguous",
            allowed_expense_versions=(
                HISTORICAL_EXPENSE_VERSION,
                CURRENT_EXPENSE_VERSION,
            ),
            notes=(
                "The query appears historical but does not name a version or date.",
                "Both supplied expense versions are retained as evidence.",
                "The source documents do not fully define historical applicability.",
            ),
            uncertainty=True,
        )

    return VersionSelection(
        mode="current",
        allowed_expense_versions=(CURRENT_EXPENSE_VERSION,),
        notes=(
            "No historical version was requested, so current expense questions use v4.0.",
        ),
        uncertainty=False,
    )


def extract_query_dates(query: str) -> tuple[date, ...]:
    """Extract explicit dates or month/year references from a query."""
    found: list[date] = []

    for year, month, day in _ISO_DATE_PATTERN.findall(query):
        parsed = _safe_date(int(year), int(month), int(day))
        if parsed is not None:
            found.append(parsed)

    for month, day, year in _US_DATE_PATTERN.findall(query):
        parsed = _safe_date(int(year), int(month), int(day))
        if parsed is not None:
            found.append(parsed)

    consumed_spans: list[tuple[int, int]] = []
    for match in _MONTH_DAY_YEAR_PATTERN.finditer(query):
        month = _MONTH_LOOKUP[match.group(1).lower()]
        parsed = _safe_date(int(match.group(3)), month, int(match.group(2)))
        if parsed is not None:
            found.append(parsed)
            consumed_spans.append(match.span())

    for match in _MONTH_YEAR_PATTERN.finditer(query):
        if any(start <= match.start() < end for start, end in consumed_spans):
            continue
        month = _MONTH_LOOKUP[match.group(1).lower()]
        parsed = _safe_date(int(match.group(2)), month, 1)
        if parsed is not None:
            found.append(parsed)
            consumed_spans.append(match.span())

    if not found:
        for year_text in _YEAR_PATTERN.findall(query):
            found.append(date(int(year_text), 1, 1))
            found.append(date(int(year_text), 12, 31))

    unique_dates = tuple(sorted(set(found)))
    return unique_dates


def tokenize_policy_text(text: str) -> list[str]:
    """Tokenize text for case-insensitive matching with light plural folding."""
    tokens = _TOKEN_PATTERN.findall(text.lower())
    return [_PLURAL_MAP.get(token, token) for token in tokens]


def expand_query(query: str) -> str:
    """Add controlled policy synonyms to a query without changing source text."""
    tokens = tokenize_policy_text(query)
    expanded = list(tokens)
    for token in tokens:
        expanded.extend(_QUERY_SYNONYMS.get(token, ()))
    return " ".join(expanded)


def build_index_text(section: PolicySection) -> str:
    """Build the searchable text for one policy section."""
    return " ".join(
        (
            section.policy_title,
            section.policy_title,
            section.version,
            section.section_title,
            section.section_title,
            section.content,
        )
    )


def _select_versions_for_dates(extracted_dates: tuple[date, ...]) -> VersionSelection:
    """Map query dates onto supplied effective dates without inventing transition rules."""
    windows = {_window_for_date(item) for item in extracted_dates}
    notes = [
        "Version selection considered the supplied effective dates: "
        "v3.0 effective January 1, 2024; v4.0 effective March 1, 2026.",
        "The source documents do not explicitly define retroactive or transitional treatment.",
    ]

    if windows == {"v3"}:
        notes.append(
            "The dated question falls after v3.0 became effective and before v4.0 became effective."
        )
        return VersionSelection(
            mode="historical_dated",
            allowed_expense_versions=(HISTORICAL_EXPENSE_VERSION,),
            notes=tuple(notes),
            uncertainty=True,
        )

    if windows == {"v4"}:
        notes.append("The dated question falls on or after the v4.0 effective date.")
        return VersionSelection(
            mode="historical_dated",
            allowed_expense_versions=(CURRENT_EXPENSE_VERSION,),
            notes=tuple(notes),
            uncertainty=False,
        )

    notes.append(
        "The query dates do not identify a single applicable supplied version."
    )
    return VersionSelection(
        mode="historical_ambiguous",
        allowed_expense_versions=(
            HISTORICAL_EXPENSE_VERSION,
            CURRENT_EXPENSE_VERSION,
        ),
        notes=tuple(notes),
        uncertainty=True,
    )


def _window_for_date(value: date) -> str:
    """Classify a date against the supplied expense-policy effective dates."""
    if value < V3_EFFECTIVE_DATE:
        return "before_v3"
    if value < V4_EFFECTIVE_DATE:
        return "v3"
    return "v4"


def _safe_date(year: int, month: int, day: int) -> date | None:
    """Return a date when the numeric parts form a real calendar day."""
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _is_expense_query(query: str) -> bool:
    """Return True when the query appears to concern expense or travel rules."""
    tokens = set(tokenize_policy_text(query))
    if "perdiem" in query.lower().replace("-", "").replace(" ", ""):
        return True
    return bool(tokens & {_PLURAL_MAP.get(term, term) for term in _EXPENSE_TERMS})


def _section_allowed(section: PolicySection, selection: VersionSelection) -> bool:
    """Keep non-expense sections and filter expense sections by selected version."""
    if section.policy_title != EXPENSE_POLICY_TITLE:
        return True
    return section.version in selection.allowed_expense_versions


def _detect_query_domains(query: str) -> frozenset[str]:
    """Identify policy domains suggested by the query wording."""
    tokens = set(tokenize_policy_text(query))
    domains: set[str] = set()
    if tokens & _AI_TERMS or "artificial intelligence" in query.lower():
        domains.add("ai")
    if tokens & {_PLURAL_MAP.get(term, term) for term in _RECORDS_TERMS}:
        domains.add("records")
    if "client" in tokens and tokens & _CLIENT_CHANNEL_TERMS:
        domains.add("records")
        if tokens & _AI_TERMS:
            domains.add("ai")
    if _is_expense_query(query):
        domains.add("expense")
    return frozenset(domains)


def _reserve_expense_sections(
    *,
    ranked_candidates: list[tuple[float, PolicySection]],
    selected: list[tuple[float, PolicySection]],
    selected_keys: set[tuple[str, int]],
    max_results: int,
    coverage_min_score: float,
    title_term: str,
) -> None:
    """Reserve one matching expense section for each retrieved policy version."""
    reserved_versions: set[str] = set()
    for score, section in ranked_candidates:
        if section.policy_title != EXPENSE_POLICY_TITLE:
            continue
        if title_term not in section.section_title.lower():
            continue
        if score < coverage_min_score or section.version in reserved_versions:
            continue
        key = (section.document_id, section.section_number)
        if key not in selected_keys and len(selected) < max_results:
            selected.append((score, section))
            selected_keys.add(key)
            reserved_versions.add(section.version)


def _section_domain(section: PolicySection) -> str:
    """Map a policy section onto a coarse retrieval domain."""
    if section.policy_title == EXPENSE_POLICY_TITLE:
        return "expense"
    if section.policy_title == "AI Use Policy":
        return "ai"
    return "records"


def _select_ranked_sections(
    query: str,
    ranked_candidates: list[tuple[float, PolicySection]],
    min_score: float,
    coverage_min_score: float,
    max_results: int,
) -> list[tuple[float, PolicySection]]:
    """Select ranked sections, reserving slots when a query spans policies."""
    eligible = [
        (score, section)
        for score, section in ranked_candidates
        if score >= min_score
    ]
    required_domains = _detect_query_domains(query)
    selected: list[tuple[float, PolicySection]] = []
    selected_keys: set[tuple[str, int]] = set()

    if len(required_domains) >= 2:
        for domain in sorted(required_domains):
            domain_matches = [
                (score, section)
                for score, section in ranked_candidates
                if _section_domain(section) == domain and score >= coverage_min_score
            ]
            for score, section in domain_matches[:2]:
                key = (section.document_id, section.section_number)
                if key not in selected_keys and len(selected) < max_results:
                    selected.append((score, section))
                    selected_keys.add(key)

    query_tokens = set(tokenize_policy_text(query))
    reserve_min_score = (
        _TITLED_COVERAGE_MIN_SCORE
        if min_score <= DEFAULT_MIN_SCORE
        else min_score
    )
    if query_tokens & _MEAL_QUERY_TERMS:
        _reserve_expense_sections(
            ranked_candidates=ranked_candidates,
            selected=selected,
            selected_keys=selected_keys,
            max_results=max_results,
            coverage_min_score=reserve_min_score,
            title_term="meal",
        )
    if query_tokens & _LODGING_QUERY_TERMS:
        _reserve_expense_sections(
            ranked_candidates=ranked_candidates,
            selected=selected,
            selected_keys=selected_keys,
            max_results=max_results,
            coverage_min_score=reserve_min_score,
            title_term="lodging",
        )
    if query_tokens & _SUBMISSION_QUERY_TERMS:
        _reserve_expense_sections(
            ranked_candidates=ranked_candidates,
            selected=selected,
            selected_keys=selected_keys,
            max_results=max_results,
            coverage_min_score=reserve_min_score,
            title_term="submission",
        )

    for score, section in eligible:
        key = (section.document_id, section.section_number)
        if key not in selected_keys and len(selected) < max_results:
            selected.append((score, section))
            selected_keys.add(key)

    selected.sort(
        key=lambda item: (
            -item[0],
            item[1].document_id,
            item[1].section_number,
        )
    )
    return selected


def _print_retrieval_demo() -> None:
    """Run the assessment demonstration queries and print ranked evidence."""
    retriever = PolicyRetriever()
    demo_queries = (
        "What's my current meal allowance?",
        "What was the meal allowance under v3.0?",
        "How did the mileage rate change?",
        "Can I use ChatGPT to write a client email?",
        "How long should AI-generated business records be retained?",
    )
    for query in demo_queries:
        response = retriever.retrieve(query)
        print(f"Query: {query}")
        print(
            f"Status: {response.query_status}; "
            f"version mode: {response.version_selection.mode}; "
            f"uncertainty: {response.version_selection.uncertainty}"
        )
        if not response.results:
            print("  No sections retrieved.")
        for result in response.results:
            print(
                f"  {result.rank}. {result.citation} "
                f"[score={result.score:.4f}; {result.section.document_id}]"
            )
        print()


if __name__ == "__main__":
    _print_retrieval_demo()
