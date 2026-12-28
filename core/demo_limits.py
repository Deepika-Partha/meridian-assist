"""Session-level demonstration limits for the Streamlit interface.

These controls reduce accidental or repeated model use in one browser session.
They are not authentication and they are not a global rate limit.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

from core.config import ConfigurationError

DEFAULT_MAX_GENERATION_REQUESTS = 20
DEFAULT_COOLDOWN_SECONDS = 5
DEFAULT_MAX_QUESTION_CHARS = 500


@dataclass(frozen=True)
class DemoLimits:
    """Configurable public-demo limits for one Streamlit session."""

    max_generation_requests: int
    cooldown_seconds: int
    max_question_chars: int


def load_demo_limits(env_file: str | None = ".env") -> DemoLimits:
    """Load demonstration limits from the environment and an optional `.env` file."""
    if env_file:
        load_dotenv(env_file, override=False)

    return DemoLimits(
        max_generation_requests=_read_non_negative_int(
            "DEMO_MAX_GENERATION_REQUESTS",
            DEFAULT_MAX_GENERATION_REQUESTS,
        ),
        cooldown_seconds=_read_non_negative_int(
            "DEMO_COOLDOWN_SECONDS",
            DEFAULT_COOLDOWN_SECONDS,
        ),
        max_question_chars=_read_positive_int(
            "DEMO_MAX_QUESTION_CHARS",
            DEFAULT_MAX_QUESTION_CHARS,
        ),
    )


def question_exceeds_limit(question: str, limits: DemoLimits) -> bool:
    """Return True when a question is longer than the configured character limit."""
    return len(question.strip()) > limits.max_question_chars


def generation_limit_reached(request_count: int, limits: DemoLimits) -> bool:
    """Return True when this session has used its generated-answer allowance."""
    return request_count >= limits.max_generation_requests


def cooldown_remaining_seconds(
    last_generation_monotonic: float | None,
    now_monotonic: float,
    limits: DemoLimits,
) -> float:
    """Return remaining cooldown seconds after the last generated request."""
    if last_generation_monotonic is None or limits.cooldown_seconds <= 0:
        return 0.0
    elapsed = now_monotonic - last_generation_monotonic
    remaining = limits.cooldown_seconds - elapsed
    return remaining if remaining > 0 else 0.0


def _read_non_negative_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None or not str(raw_value).strip():
        return default
    try:
        value = int(str(raw_value).strip())
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer") from exc
    if value < 0:
        raise ConfigurationError(f"{name} must be at least 0")
    return value


def _read_positive_int(name: str, default: int) -> int:
    value = _read_non_negative_int(name, default)
    if value < 1:
        raise ConfigurationError(f"{name} must be at least 1")
    return value
