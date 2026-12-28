"""Tests for demonstration limits and generation prechecks."""

from __future__ import annotations

import pytest

from core.assistant import PolicyAssistant
from core.config import AppConfig, ConfigurationError
from core.demo_limits import (
    cooldown_remaining_seconds,
    generation_limit_reached,
    load_demo_limits,
    question_exceeds_limit,
)
from core.retriever import PolicyRetriever


@pytest.fixture(scope="module")
def retriever() -> PolicyRetriever:
    return PolicyRetriever()


def _config() -> AppConfig:
    return AppConfig(
        gemini_api_key="test-key-not-real",
        gemini_model="gemini-3.5-flash-lite",
        gemini_timeout_ms=30000,
        temperature=0.1,
        max_output_tokens=1024,
    )


def test_default_demo_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEMO_MAX_GENERATION_REQUESTS", raising=False)
    monkeypatch.delenv("DEMO_COOLDOWN_SECONDS", raising=False)
    monkeypatch.delenv("DEMO_MAX_QUESTION_CHARS", raising=False)
    limits = load_demo_limits(env_file=None)

    assert limits.max_generation_requests == 20
    assert limits.cooldown_seconds == 5
    assert limits.max_question_chars == 500


def test_demo_limits_read_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_MAX_GENERATION_REQUESTS", "3")
    monkeypatch.setenv("DEMO_COOLDOWN_SECONDS", "0")
    monkeypatch.setenv("DEMO_MAX_QUESTION_CHARS", "120")
    limits = load_demo_limits(env_file=None)

    assert limits.max_generation_requests == 3
    assert limits.cooldown_seconds == 0
    assert limits.max_question_chars == 120


def test_invalid_demo_limit_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_MAX_QUESTION_CHARS", "0")
    with pytest.raises(ConfigurationError, match="DEMO_MAX_QUESTION_CHARS"):
        load_demo_limits(env_file=None)


def test_question_length_and_generation_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_MAX_GENERATION_REQUESTS", "2")
    monkeypatch.setenv("DEMO_COOLDOWN_SECONDS", "5")
    monkeypatch.setenv("DEMO_MAX_QUESTION_CHARS", "10")
    limits = load_demo_limits(env_file=None)

    assert question_exceeds_limit("short", limits) is False
    assert question_exceeds_limit("this is too long", limits) is True
    assert generation_limit_reached(1, limits) is False
    assert generation_limit_reached(2, limits) is True
    assert cooldown_remaining_seconds(None, 10.0, limits) == 0.0
    assert cooldown_remaining_seconds(8.0, 10.0, limits) == 3.0
    assert cooldown_remaining_seconds(1.0, 10.0, limits) == 0.0


def test_requires_generation_is_false_for_out_of_scope_questions(
    retriever: PolicyRetriever,
) -> None:
    assistant = PolicyAssistant(retriever=retriever, config=_config())

    assert assistant.requires_generation("What is the weather in Boston today?") is False
    assert assistant.requires_generation("What is the current meal allowance?") is True
