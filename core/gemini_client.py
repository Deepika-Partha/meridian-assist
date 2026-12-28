"""Gemini model client using the maintained google-genai SDK."""

from __future__ import annotations

import json
from typing import Any, Protocol

from google import genai
from google.genai import errors, types

from core.config import AppConfig, ConfigurationError, require_gemini_api_key

RESPONSE_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "status": {
            "type": "string",
            "enum": ["ANSWERED", "NEEDS_CLARIFICATION", "HUMAN_REVIEW_REQUIRED"],
        },
        "citation_ids": {"type": "array", "items": {"type": "string"}},
        "requires_human_review": {"type": "boolean"},
        "escalation_department": {"type": ["string", "null"]},
        "limitations": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "answer",
        "status",
        "citation_ids",
        "requires_human_review",
        "escalation_department",
        "limitations",
    ],
}


class ModelServiceError(Exception):
    """Raised when the model service fails or returns unusable output."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code


class ModelClient(Protocol):
    """Protocol for structured JSON generation clients."""

    def generate_json(self, *, system_instruction: str, user_prompt: str) -> dict[str, Any]:
        """Return a parsed JSON object from the model."""


class GeminiModelClient:
    """Call Gemini with structured JSON output and explicit generation settings."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._client: genai.Client | None = None

    def generate_json(self, *, system_instruction: str, user_prompt: str) -> dict[str, Any]:
        """Generate a structured JSON object from Gemini.

        Raises:
            ConfigurationError: If the API key is missing.
            ModelServiceError: If the service fails or the payload is unusable.
        """
        client = self._get_client()
        try:
            response = client.models.generate_content(
                model=self._config.gemini_model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=self._config.temperature,
                    max_output_tokens=self._config.max_output_tokens,
                    response_mime_type="application/json",
                    response_json_schema=RESPONSE_JSON_SCHEMA,
                ),
            )
        except errors.ClientError as exc:
            raise _map_client_error(exc) from exc
        except errors.ServerError as exc:
            raise ModelServiceError(
                "The model service returned a server error.",
                retryable=True,
                status_code=_status_code(exc),
            ) from exc
        except errors.APIError as exc:
            raise ModelServiceError(
                "The model service request failed.",
                retryable=True,
                status_code=_status_code(exc),
            ) from exc
        except TimeoutError as exc:
            raise ModelServiceError(
                "The model service request timed out.",
                retryable=True,
            ) from exc
        except OSError as exc:
            raise ModelServiceError(
                "The model service could not be reached.",
                retryable=True,
            ) from exc

        return _parse_model_payload(response)

    def _get_client(self) -> genai.Client:
        """Create the SDK client on first use after validating configuration."""
        if self._client is None:
            api_key = require_gemini_api_key(self._config)
            self._client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=self._config.gemini_timeout_ms),
            )
        return self._client


def _status_code(exc: errors.APIError) -> int | None:
    """Return the HTTP status code from a Gemini SDK error, if present."""
    code = getattr(exc, "code", None)
    return code if isinstance(code, int) else None


def _sanitized_error_text(exc: errors.APIError) -> str:
    """Return a lowercase status and message string with no request payload."""
    parts: list[str] = []
    status = getattr(exc, "status", None)
    if isinstance(status, str) and status.strip():
        parts.append(status.strip())
    message = getattr(exc, "message", None)
    if isinstance(message, str) and message.strip():
        parts.append(message.strip())
    return " ".join(parts).lower()


def _map_client_error(exc: errors.ClientError) -> ModelServiceError:
    """Map Gemini client errors without exposing credentials or raw prompts."""
    status_code = _status_code(exc)
    error_text = _sanitized_error_text(exc)
    if status_code == 429 or "resource_exhausted" in error_text:
        return ModelServiceError(
            "The model service rate-limited the request.",
            retryable=True,
            status_code=status_code,
        )
    if (
        status_code in {401, 403}
        or "api key not valid" in error_text
        or "invalid api key" in error_text
        or "api_key_invalid" in error_text
        or "unauthenticated" in error_text
    ):
        return ModelServiceError(
            "The model service rejected the configured credentials.",
            retryable=False,
            status_code=status_code,
        )
    if status_code == 404 or "not_found" in error_text:
        return ModelServiceError(
            "The configured Gemini model is unavailable.",
            retryable=False,
            status_code=status_code,
        )
    return ModelServiceError(
        "The model service rejected the request.",
        retryable=False,
        status_code=status_code,
    )


def _parse_model_payload(response: types.GenerateContentResponse) -> dict[str, Any]:
    """Parse structured model output into a dictionary."""
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, dict):
        return parsed

    raw_text = getattr(response, "text", None)
    if not raw_text or not str(raw_text).strip():
        raise ModelServiceError("The model returned an empty response.", retryable=True)

    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ModelServiceError(
            "The model returned malformed JSON.",
            retryable=True,
        ) from exc

    if not isinstance(payload, dict):
        raise ModelServiceError(
            "The model returned JSON that is not an object.",
            retryable=True,
        )
    return payload


def build_model_client(config: AppConfig) -> GeminiModelClient:
    """Validate configuration and return a Gemini client wrapper."""
    if not config.has_gemini_api_key:
        raise ConfigurationError(
            "GEMINI_API_KEY is not configured. Set it in the environment or .env file."
        )
    return GeminiModelClient(config)
