"""Load Meridian Hall Partners policy Markdown files into structured sections.

This module is responsible only for ingestion: discovering source files,
extracting document metadata, splitting numbered sections, and producing
immutable ``PolicySection`` records. Version selection and retrieval are
handled by later components.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

DEFAULT_POLICIES_DIR = Path(__file__).resolve().parent.parent / "data" / "policies"

_TITLE_PATTERN = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_ORG_TITLE_PREFIX = "Meridian Hall Partners:"
_VERSION_PATTERN = re.compile(r"^\*\*Version:\*\*\s*(.+?)\s*$", re.MULTILINE)
_EFFECTIVE_DATE_PATTERN = re.compile(
    r"^\*\*Effective date:\*\*\s*(.+?)\s*$", re.MULTILINE
)
_POLICY_OWNER_PATTERN = re.compile(
    r"^\*\*Policy owner:\*\*\s*(.+?)\s*$", re.MULTILINE
)
_SECTION_HEADING_PATTERN = re.compile(r"^##\s+(\d+)\.\s+(.+?)\s*$", re.MULTILINE)
_DOCUMENT_ID_PATTERN = re.compile(r"^(\d+)_")
_EFFECTIVE_DATE_FORMAT = "%B %d, %Y"


class PolicyLoaderError(Exception):
    """Raised when policy files cannot be discovered or parsed."""


@dataclass(frozen=True)
class PolicySection:
    """Immutable representation of one numbered policy section."""

    document_id: str
    policy_title: str
    version: str
    effective_date: date
    policy_owner: str
    section_number: int
    section_title: str
    content: str
    source_file: str

    @property
    def citation(self) -> str:
        """Return a human-readable citation for this section."""
        return (
            f"{self.policy_title} v{self.version}, "
            f"§{self.section_number} — {self.section_title}"
        )


def discover_policy_files(policies_dir: Path | str | None = None) -> tuple[Path, ...]:
    """Return Markdown policy files in deterministic filename order.

    Args:
        policies_dir: Directory containing policy Markdown files. Defaults to
            ``data/policies`` relative to the project root.

    Returns:
        A tuple of policy file paths.

    Raises:
        PolicyLoaderError: If the directory is missing, is not a directory, or
            contains no Markdown files.
    """
    directory = _resolve_policies_dir(policies_dir)
    if not directory.exists():
        raise PolicyLoaderError(f"Policy directory does not exist: {directory}")
    if not directory.is_dir():
        raise PolicyLoaderError(f"Policy path is not a directory: {directory}")

    policy_files = tuple(sorted(directory.glob("*.md")))
    if not policy_files:
        raise PolicyLoaderError(
            f"No Markdown policy files found in directory: {directory}"
        )
    return policy_files


def load_policies(
    policies_dir: Path | str | None = None,
) -> tuple[PolicySection, ...]:
    """Load every numbered section from the supplied policy directory.

    This is the public ingestion entry point used by retrieval. It preserves
    each policy version as a separate document.
    """
    return load_policy_sections(policies_dir)


def load_policy_sections(
    policies_dir: Path | str | None = None,
) -> tuple[PolicySection, ...]:
    """Load every numbered section from the supplied policy directory.

    Each source file is parsed independently. Historical and current versions
    of the same policy title are preserved as separate documents.

    Args:
        policies_dir: Directory containing policy Markdown files. Defaults to
            ``data/policies`` relative to the project root.

    Returns:
        A tuple of ``PolicySection`` objects in file and section order.

    Raises:
        PolicyLoaderError: If discovery fails or any document is malformed.
    """
    sections: list[PolicySection] = []
    for policy_file in discover_policy_files(policies_dir):
        sections.extend(parse_policy_file(policy_file))
    return tuple(sections)


def parse_policy_file(policy_file: Path | str) -> tuple[PolicySection, ...]:
    """Parse a single policy Markdown file into numbered sections.

    Args:
        policy_file: Path to a UTF-8 Markdown policy document.

    Returns:
        A tuple of ``PolicySection`` objects for that document.

    Raises:
        PolicyLoaderError: If the file is unreadable or required content is
            missing or malformed.
    """
    path = Path(policy_file)
    if not path.is_file():
        raise PolicyLoaderError(f"Policy file does not exist: {path}")

    try:
        raw_text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise PolicyLoaderError(
            f"Policy file is not valid UTF-8: {path}"
        ) from exc
    except OSError as exc:
        raise PolicyLoaderError(f"Unable to read policy file {path}: {exc}") from exc

    return parse_policy_text(raw_text, source_file=path.name)


def parse_policy_text(raw_text: str, source_file: str) -> tuple[PolicySection, ...]:
    """Parse policy Markdown text into numbered sections.

    Args:
        raw_text: Full Markdown document contents.
        source_file: Original filename used for traceability and document IDs.

    Returns:
        A tuple of ``PolicySection`` objects.

    Raises:
        PolicyLoaderError: If required metadata or sections are missing or
            malformed.
    """
    if not raw_text.strip():
        raise PolicyLoaderError(f"Policy file is empty: {source_file}")

    document_id = _extract_document_id(source_file)
    policy_title = _extract_policy_title(raw_text, source_file)
    version = _extract_required_field(
        raw_text, _VERSION_PATTERN, "Version", source_file
    )
    effective_date = _parse_effective_date(raw_text, source_file)
    policy_owner = _extract_required_field(
        raw_text, _POLICY_OWNER_PATTERN, "Policy owner", source_file
    )
    section_matches = list(_SECTION_HEADING_PATTERN.finditer(raw_text))
    if not section_matches:
        raise PolicyLoaderError(
            f"No numbered level-two sections found in {source_file}"
        )

    sections: list[PolicySection] = []
    seen_section_numbers: set[int] = set()
    for index, match in enumerate(section_matches):
        section_number = int(match.group(1))
        section_title = match.group(2).strip()
        if section_number in seen_section_numbers:
            raise PolicyLoaderError(
                f"Duplicate section number {section_number} in {source_file}"
            )
        seen_section_numbers.add(section_number)

        content_start = match.end()
        content_end = (
            section_matches[index + 1].start()
            if index + 1 < len(section_matches)
            else len(raw_text)
        )
        content = raw_text[content_start:content_end].strip()
        if not content:
            raise PolicyLoaderError(
                f"Section {section_number} ({section_title}) is empty in {source_file}"
            )
        if not section_title:
            raise PolicyLoaderError(
                f"Section {section_number} is missing a title in {source_file}"
            )

        sections.append(
            PolicySection(
                document_id=document_id,
                policy_title=policy_title,
                version=version,
                effective_date=effective_date,
                policy_owner=policy_owner,
                section_number=section_number,
                section_title=section_title,
                content=content,
                source_file=source_file,
            )
        )

    return tuple(sections)


def _resolve_policies_dir(policies_dir: Path | str | None) -> Path:
    """Resolve the policy directory, using the project default when omitted."""
    if policies_dir is None:
        return DEFAULT_POLICIES_DIR
    return Path(policies_dir)


def _extract_document_id(source_file: str) -> str:
    """Derive a stable document identifier from the source filename prefix."""
    match = _DOCUMENT_ID_PATTERN.match(Path(source_file).name)
    if match is None:
        raise PolicyLoaderError(
            f"Policy filename must start with a numeric document prefix: {source_file}"
        )
    return f"POL-{int(match.group(1)):03d}"


def _extract_policy_title(raw_text: str, source_file: str) -> str:
    """Extract the official policy title from the level-one Markdown heading."""
    match = _TITLE_PATTERN.search(raw_text)
    if match is None:
        raise PolicyLoaderError(f"Missing document title in {source_file}")

    heading = match.group(1).strip()
    if heading.lower().startswith(_ORG_TITLE_PREFIX.lower()):
        title = heading[len(_ORG_TITLE_PREFIX) :].strip()
    else:
        title = heading

    if not title:
        raise PolicyLoaderError(f"Document title is empty in {source_file}")
    return title


def _extract_required_field(
    raw_text: str,
    pattern: re.Pattern[str],
    field_name: str,
    source_file: str,
) -> str:
    """Extract a required metadata field or raise a descriptive error."""
    match = pattern.search(raw_text)
    if match is None:
        raise PolicyLoaderError(f"Missing {field_name} metadata in {source_file}")

    value = match.group(1).strip()
    if not value:
        raise PolicyLoaderError(f"{field_name} metadata is empty in {source_file}")
    return value


def _parse_effective_date(raw_text: str, source_file: str) -> date:
    """Parse the effective date metadata into a ``date`` object."""
    raw_date = _extract_required_field(
        raw_text, _EFFECTIVE_DATE_PATTERN, "Effective date", source_file
    )
    try:
        return datetime.strptime(raw_date, _EFFECTIVE_DATE_FORMAT).date()
    except ValueError as exc:
        raise PolicyLoaderError(
            f"Malformed effective date '{raw_date}' in {source_file}; "
            f"expected format like 'March 1, 2026'"
        ) from exc


def _print_load_summary(sections: tuple[PolicySection, ...]) -> None:
    """Print a concise ingestion summary for command-line verification."""
    source_files = sorted({section.source_file for section in sections})
    print(f"Loaded {len(sections)} sections from {len(source_files)} policy files.")
    for section in sections:
        print(section.citation)


if __name__ == "__main__":
    loaded_sections = load_policy_sections()
    _print_load_summary(loaded_sections)
