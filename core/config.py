"""Runtime configuration for Meridian Assist.

Credentials are read from the environment. This module never logs or returns
secret values in diagnostic messages.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_TIMEOUT_MS = 30_000
DEFAULT_TEMPERATURE = 0.1
DEFAULT_MAX_OUTPUT_TOKENS = 1024
PLACEHOLDER_API_KEYS = frozenset(
    {
        "replace_with_your_api_key",
        "your-gemini-api-key",
        "xyz",
    }
)


class ConfigurationError(Exception):
    """Raised when required runtime configuration is missing or invalid."""


@dataclass(frozen=True)
class AppConfig:
    """Immutable application configuration."""

    gemini_api_key: str | None
    gemini_model: str
    gemini_timeout_ms: int
    temperature: float
    max_output_tokens: int

    @property
    def has_gemini_api_key(self) -> bool:
        """Return True when a usable Gemini API key is configured."""
        return bool(self.gemini_api_key)


def load_config(env_file: str | None = ".env") -> AppConfig:
    """Load configuration from environment variables and an optional `.env` file.

    Args:
        env_file: Path to a dotenv file. Pass ``None`` to skip file loading.

    Returns:
        An ``AppConfig`` instance. The API key may be absent; callers that need
        Gemini must validate it before making a request.

    Raises:
        ConfigurationError: If a numeric or model setting is invalid.
    """
    if env_file:
        load_dotenv(env_file, override=False)

    raw_key = os.getenv("GEMINI_API_KEY", "").strip()
    api_key = None if not raw_key or raw_key in PLACEHOLDER_API_KEYS else raw_key

    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
    if not model:
        raise ConfigurationError("GEMINI_MODEL must not be empty")

    timeout_ms = _read_positive_int(
        "GEMINI_TIMEOUT_MS", DEFAULT_GEMINI_TIMEOUT_MS
    )
    max_output_tokens = _read_positive_int(
        "GEMINI_MAX_OUTPUT_TOKENS", DEFAULT_MAX_OUTPUT_TOKENS
    )
    temperature = _read_temperature("GEMINI_TEMPERATURE", DEFAULT_TEMPERATURE)

    return AppConfig(
        gemini_api_key=api_key,
        gemini_model=model,
        gemini_timeout_ms=timeout_ms,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )


def require_gemini_api_key(config: AppConfig) -> str:
    """Return the configured API key or raise a configuration error."""
    if not config.gemini_api_key:
        raise ConfigurationError(
            "GEMINI_API_KEY is not configured. Set it in the environment or .env file."
        )
    return config.gemini_api_key


def _read_positive_int(name: str, default: int) -> int:
    """Read a positive integer environment variable."""
    raw_value = os.getenv(name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer") from exc
    if value < 1:
        raise ConfigurationError(f"{name} must be at least 1")
    return value


def _read_temperature(name: str, default: float) -> float:
    """Read a generation temperature between 0.0 and 2.0."""
    raw_value = os.getenv(name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a number") from exc
    if not 0.0 <= value <= 2.0:
        raise ConfigurationError(f"{name} must be between 0.0 and 2.0")
    return value
