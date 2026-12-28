"""Shared response models for grounded policy answers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ResponseStatus = Literal[
    "ANSWERED",
    "NEEDS_CLARIFICATION",
    "HUMAN_REVIEW_REQUIRED",
]

ALLOWED_STATUSES: frozenset[str] = frozenset(
    {"ANSWERED", "NEEDS_CLARIFICATION", "HUMAN_REVIEW_REQUIRED"}
)


@dataclass(frozen=True)
class Citation:
    """Validated reference to a retrieved policy section."""

    source_id: str
    citation: str
    document_id: str
    version: str
    section_number: int
    section_title: str


@dataclass(frozen=True)
class AssistantResponse:
    """Employee-facing assistant response contract."""

    answer: str
    status: ResponseStatus
    citations: tuple[Citation, ...]
    requires_human_review: bool
    escalation_department: str | None
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class EvidenceItem:
    """One retrieved section labeled with an application-assigned source ID."""

    source_id: str
    citation: str
    document_id: str
    policy_title: str
    version: str
    effective_date: str
    policy_owner: str
    section_number: int
    section_title: str
    content: str
    score: float
    rank: int
