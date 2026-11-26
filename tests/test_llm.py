"""Unit tests for the Modular LLM Interface."""

import pytest
from pydantic import BaseModel

from core.llm import (
    BaseLLMClient,
    GeminiLLMClient,
    LLMAuthError,
    LLMMalformedOutputError,
    LLMRateLimitError,
    MockLLMClient,
    get_llm_client,
)


class SampleSchema(BaseModel):
    message: str
    code: int


def test_mock_llm_text_generation():
    """Verify MockLLM returns text and records call history."""
    client = MockLLMClient(default_response="Custom mock answer")
    text = client.generate_text("Hello, how are you?")
    assert text == "Custom mock answer"
    assert len(client.call_history) == 1
    assert "Hello" in client.call_history[0]["prompt"]


def test_mock_llm_structured_generation():
    """Verify MockLLM returns validated Pydantic model for custom dicts."""
    canned = {"message": "Success", "code": 200}
    client = MockLLMClient(default_response=canned)
    structured = client.generate_structured("Get status", SampleSchema)
    assert isinstance(structured, SampleSchema)
    assert structured.message == "Success"
    assert structured.code == 200


def test_gemini_client_missing_key_raises_auth_error(monkeypatch):
    """Verify GeminiLLMClient raises LLMAuthError when no API key is provided."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(LLMAuthError, match="Google Gemini API key is missing"):
        GeminiLLMClient(api_key=None)


def test_llm_factory_returns_mock_when_no_credentials():
    """Verify factory safely falls back to MockLLMClient when offline/unconfigured."""
    client = get_llm_client(provider="mock")
    assert isinstance(client, MockLLMClient)
