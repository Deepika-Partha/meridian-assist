"""Tests for Gemini client error mapping and structured-output configuration."""

from __future__ import annotations

from google.genai import errors, types

from core.gemini_client import RESPONSE_JSON_SCHEMA, GeminiModelClient, _map_client_error
from core.config import AppConfig


def _client_error(code: int, message: str, status: str) -> errors.ClientError:
    return errors.ClientError(
        code,
        {"error": {"code": code, "message": message, "status": status}},
    )


def test_invalid_api_key_http_400_maps_to_credentials_error() -> None:
    mapped = _map_client_error(
        _client_error(
            400,
            "API key not valid. Please pass a valid API key.",
            "INVALID_ARGUMENT",
        )
    )

    assert mapped.retryable is False
    assert mapped.status_code == 400
    assert "credentials" in str(mapped).lower()
    assert "xyz" not in str(mapped).lower()


def test_http_401_maps_to_credentials_error() -> None:
    mapped = _map_client_error(
        _client_error(401, "Request had invalid authentication credentials.", "UNAUTHENTICATED")
    )

    assert "credentials" in str(mapped).lower()
    assert mapped.status_code == 401


def test_missing_model_maps_to_unavailable_model() -> None:
    mapped = _map_client_error(
        _client_error(404, "models/gemini-2.5-flash is not found.", "NOT_FOUND")
    )

    assert "unavailable" in str(mapped).lower()
    assert mapped.status_code == 404


def test_quota_error_is_retryable() -> None:
    mapped = _map_client_error(
        _client_error(429, "Resource has been exhausted.", "RESOURCE_EXHAUSTED")
    )

    assert mapped.retryable is True
    assert "rate-limited" in str(mapped).lower()


def test_schema_rejection_keeps_generic_safe_message() -> None:
    mapped = _map_client_error(
        _client_error(
            400,
            "Invalid JSON payload received. Unknown name \"responseJsonSchema\".",
            "INVALID_ARGUMENT",
        )
    )

    assert str(mapped) == "The model service rejected the request."
    assert mapped.status_code == 400
    assert "responseJsonSchema" not in str(mapped)


def test_generate_content_config_accepts_response_json_schema() -> None:
    config = types.GenerateContentConfig(
        temperature=0.1,
        max_output_tokens=1024,
        response_mime_type="application/json",
        response_json_schema=RESPONSE_JSON_SCHEMA,
    )

    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == RESPONSE_JSON_SCHEMA
    assert "answer" in RESPONSE_JSON_SCHEMA["required"]
    assert RESPONSE_JSON_SCHEMA["properties"]["escalation_department"]["type"] == [
        "string",
        "null",
    ]


def test_gemini_client_does_not_create_sdk_client_until_needed() -> None:
    client = GeminiModelClient(
        AppConfig(
            gemini_api_key=None,
            gemini_model="gemini-2.5-flash",
            gemini_timeout_ms=30000,
            temperature=0.1,
            max_output_tokens=1024,
        )
    )

    assert client._client is None
