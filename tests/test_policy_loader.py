"""Tests for policy discovery, parsing, citations, and validation."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from core.policy_loader import (
    PolicyLoaderError,
    PolicySection,
    discover_policy_files,
    load_policy_sections,
    parse_policy_file,
    parse_policy_text,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
POLICIES_DIR = PROJECT_ROOT / "data" / "policies"

VALID_POLICY_TEMPLATE = """# Meridian Hall Partners: Sample Policy

**Version:** 1.0
**Effective date:** March 1, 2026
**Policy owner:** Finance Operations (Dana Whitfield)
**Last reviewed:** February 12, 2026

## 1. Purpose
This section explains the sample policy.

## 2. Details
- First requirement
- Second requirement
"""


def _write_policy(directory: Path, filename: str, contents: str) -> Path:
    """Write a temporary policy file and return its path."""
    path = directory / filename
    path.write_text(contents, encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def loaded_sections() -> tuple[PolicySection, ...]:
    """Load the supplied policy corpus once for read-only assertions."""
    return load_policy_sections(POLICIES_DIR)


def test_discovers_exactly_four_supplied_policy_files() -> None:
    policy_files = discover_policy_files(POLICIES_DIR)
    filenames = [path.name for path in policy_files]

    assert len(policy_files) == 4
    assert filenames == [
        "01_Expense_and_Travel_Policy_v4.0.md",
        "02_Expense_and_Travel_Policy_v3.0.md",
        "03_Records_and_Communications_Policy_v2.1.md",
        "04_AI_Use_Policy_v1.2.md",
    ]


def test_extracts_thirty_one_numbered_sections(
    loaded_sections: tuple[PolicySection, ...],
) -> None:
    assert len(loaded_sections) == 31


def test_extracts_correct_document_titles_and_versions(
    loaded_sections: tuple[PolicySection, ...],
) -> None:
    documents = {
        (section.source_file, section.document_id, section.policy_title, section.version)
        for section in loaded_sections
    }

    assert documents == {
        (
            "01_Expense_and_Travel_Policy_v4.0.md",
            "POL-001",
            "Expense and Travel Policy",
            "4.0",
        ),
        (
            "02_Expense_and_Travel_Policy_v3.0.md",
            "POL-002",
            "Expense and Travel Policy",
            "3.0",
        ),
        (
            "03_Records_and_Communications_Policy_v2.1.md",
            "POL-003",
            "Records and Communications Policy",
            "2.1",
        ),
        (
            "04_AI_Use_Policy_v1.2.md",
            "POL-004",
            "AI Use Policy",
            "1.2",
        ),
    }


def test_extracts_correct_effective_dates_and_owners(
    loaded_sections: tuple[PolicySection, ...],
) -> None:
    metadata_by_file = {
        section.source_file: (section.effective_date, section.policy_owner)
        for section in loaded_sections
    }

    assert metadata_by_file["01_Expense_and_Travel_Policy_v4.0.md"] == (
        date(2026, 3, 1),
        "Finance Operations (Dana Whitfield)",
    )
    assert metadata_by_file["02_Expense_and_Travel_Policy_v3.0.md"] == (
        date(2024, 1, 1),
        "Finance Operations (Dana Whitfield)",
    )
    assert metadata_by_file["03_Records_and_Communications_Policy_v2.1.md"] == (
        date(2025, 1, 15),
        "Compliance (Marcus Lee)",
    )
    assert metadata_by_file["04_AI_Use_Policy_v1.2.md"] == (
        date(2025, 9, 1),
        "Technology Services (Jordan Ellis)",
    )


def test_preserves_both_expense_policy_versions(
    loaded_sections: tuple[PolicySection, ...],
) -> None:
    expense_sections = [
        section
        for section in loaded_sections
        if section.policy_title == "Expense and Travel Policy"
    ]
    versions = {section.version for section in expense_sections}
    v4_meals = next(
        section
        for section in expense_sections
        if section.version == "4.0" and section.section_number == 4
    )
    v3_meals = next(
        section
        for section in expense_sections
        if section.version == "3.0" and section.section_number == 4
    )

    assert versions == {"3.0", "4.0"}
    assert len(expense_sections) == 18
    assert "$100 per person per day" in v4_meals.content
    assert "$75 per person per day" in v3_meals.content
    assert v4_meals.document_id != v3_meals.document_id


def test_preserves_correct_section_numbering(
    loaded_sections: tuple[PolicySection, ...],
) -> None:
    sections_by_file: dict[str, list[int]] = {}
    titles_by_file: dict[str, list[str]] = {}
    for section in loaded_sections:
        sections_by_file.setdefault(section.source_file, []).append(
            section.section_number
        )
        titles_by_file.setdefault(section.source_file, []).append(section.section_title)

    assert sections_by_file["01_Expense_and_Travel_Policy_v4.0.md"] == list(range(1, 10))
    assert sections_by_file["02_Expense_and_Travel_Policy_v3.0.md"] == list(range(1, 10))
    assert sections_by_file["03_Records_and_Communications_Policy_v2.1.md"] == list(
        range(1, 7)
    )
    assert sections_by_file["04_AI_Use_Policy_v1.2.md"] == list(range(1, 8))
    assert titles_by_file["01_Expense_and_Travel_Policy_v4.0.md"][3] == "Meals"
    assert titles_by_file["03_Records_and_Communications_Policy_v2.1.md"][1] == "Retention"
    assert titles_by_file["04_AI_Use_Policy_v1.2.md"][2] == "Data classification"


def test_formats_citations_from_source_metadata(
    loaded_sections: tuple[PolicySection, ...],
) -> None:
    meals_v4 = next(
        section
        for section in loaded_sections
        if section.source_file == "01_Expense_and_Travel_Policy_v4.0.md"
        and section.section_number == 4
    )
    ai_tools = next(
        section
        for section in loaded_sections
        if section.source_file == "04_AI_Use_Policy_v1.2.md"
        and section.section_number == 2
    )

    assert meals_v4.citation == "Expense and Travel Policy v4.0, §4 — Meals"
    assert ai_tools.citation == "AI Use Policy v1.2, §2 — Approved tools"


def test_preserves_markdown_tables_and_bullet_lists(
    loaded_sections: tuple[PolicySection, ...],
) -> None:
    meals_v4 = next(
        section
        for section in loaded_sections
        if section.source_file == "01_Expense_and_Travel_Policy_v4.0.md"
        and section.section_number == 4
    )
    data_classification = next(
        section
        for section in loaded_sections
        if section.source_file == "04_AI_Use_Policy_v1.2.md"
        and section.section_number == 3
    )

    assert "- Meals while traveling are reimbursed up to **$100 per person per day**." in (
        meals_v4.content
    )
    assert "- Alcohol is not reimbursable under any circumstances." in meals_v4.content
    assert "| Level | Examples | AI tool rule |" in data_classification.content
    assert "|---|---|---|" in data_classification.content
    assert "| Public | Published marketing, public filings | Any approved tool |" in (
        data_classification.content
    )
    assert (
        "**Social Security numbers and full account numbers must never be entered "
        "into any AI tool.**"
    ) in data_classification.content


def test_policy_section_is_immutable(loaded_sections: tuple[PolicySection, ...]) -> None:
    section = loaded_sections[0]
    with pytest.raises(AttributeError):
        section.version = "9.9"  # type: ignore[misc]


def test_rejects_missing_metadata(tmp_path: Path) -> None:
    missing_version = VALID_POLICY_TEMPLATE.replace("**Version:** 1.0\n", "")
    _write_policy(tmp_path, "01_Sample_Policy.md", missing_version)

    with pytest.raises(PolicyLoaderError, match="Missing Version metadata"):
        load_policy_sections(tmp_path)


def test_rejects_malformed_dates(tmp_path: Path) -> None:
    malformed_date = VALID_POLICY_TEMPLATE.replace(
        "**Effective date:** March 1, 2026",
        "**Effective date:** 2026-03-01",
    )
    _write_policy(tmp_path, "01_Sample_Policy.md", malformed_date)

    with pytest.raises(PolicyLoaderError, match="Malformed effective date"):
        load_policy_sections(tmp_path)


def test_rejects_empty_sections(tmp_path: Path) -> None:
    empty_section = """# Meridian Hall Partners: Sample Policy

**Version:** 1.0
**Effective date:** March 1, 2026
**Policy owner:** Finance Operations (Dana Whitfield)

## 1. Purpose

## 2. Details
This section has content.
"""
    _write_policy(tmp_path, "01_Sample_Policy.md", empty_section)

    with pytest.raises(PolicyLoaderError, match="Section 1 \\(Purpose\\) is empty"):
        load_policy_sections(tmp_path)


def test_rejects_empty_policy_directory(tmp_path: Path) -> None:
    with pytest.raises(PolicyLoaderError, match="No Markdown policy files found"):
        load_policy_sections(tmp_path)


def test_rejects_missing_policy_directory(tmp_path: Path) -> None:
    missing_dir = tmp_path / "does-not-exist"

    with pytest.raises(PolicyLoaderError, match="Policy directory does not exist"):
        discover_policy_files(missing_dir)


def test_rejects_missing_document_title(tmp_path: Path) -> None:
    untitled = VALID_POLICY_TEMPLATE.replace(
        "# Meridian Hall Partners: Sample Policy\n\n",
        "",
    )
    path = _write_policy(tmp_path, "01_Sample_Policy.md", untitled)

    with pytest.raises(PolicyLoaderError, match="Missing document title"):
        parse_policy_file(path)


def test_parse_policy_text_requires_numbered_sections() -> None:
    unsectioned = """# Meridian Hall Partners: Sample Policy

**Version:** 1.0
**Effective date:** March 1, 2026
**Policy owner:** Finance Operations (Dana Whitfield)

This document has metadata but no numbered sections.
"""

    with pytest.raises(PolicyLoaderError, match="No numbered level-two sections"):
        parse_policy_text(unsectioned, "01_Sample_Policy.md")
