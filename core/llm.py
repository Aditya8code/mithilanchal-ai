"""Modular LLM Interface for MITHILANCHAL AI.

Provides a unified, provider-independent abstraction for LLM interactions.
Supports Google Gemini, OpenAI-compatible APIs, and a Mock LLM for offline testing.
"""

from abc import ABC, abstractmethod
import json
import logging
import os
import re
from typing import Any, Type

from pydantic import BaseModel, ValidationError

from core.config import GEMINI_API_KEY, OPENAI_API_KEY

logger = logging.getLogger(__name__)


# ============================================================================
# LLM Exceptions
# ============================================================================

class LLMError(Exception):
    """Base exception for LLM errors."""
    pass


class LLMAuthError(LLMError):
    """Authentication or missing API key error."""
    pass


class LLMRateLimitError(LLMError):
    """Rate limit or quota exceeded error."""
    pass


class LLMMalformedOutputError(LLMError):
    """LLM response could not be parsed into expected schema."""
    pass


# ============================================================================
# Base LLM Client Interface
# ============================================================================

class BaseLLMClient(ABC):
    """Abstract interface for LLM providers."""

    @abstractmethod
    def generate_text(self, prompt: str, system_instruction: str | None = None) -> str:
        """Generate raw text completion."""
        pass

    @abstractmethod
    def generate_structured(
        self,
        prompt: str,
        schema: Type[BaseModel],
        system_instruction: str | None = None,
    ) -> BaseModel:
        """Generate structured response validated against a Pydantic schema."""
        pass


# ============================================================================
# Google Gemini Client
# ============================================================================

class GeminiLLMClient(BaseLLMClient):
    """Google Gemini LLM client using the official google-genai SDK."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gemini-2.5-flash",
    ) -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY
        if not self.api_key or not self.api_key.strip():
            raise LLMAuthError("Google Gemini API key is missing. Set GEMINI_API_KEY in .env.")

        self.model = os.getenv("GEMINI_MODEL", model)
        try:
            from google import genai
            self.client = genai.Client(api_key=self.api_key.strip())
        except Exception as exc:
            raise LLMError(f"Failed to initialize Google GenAI client: {exc}")

    def generate_text(self, prompt: str, system_instruction: str | None = None) -> str:
        try:
            config = {}
            if system_instruction:
                config["system_instruction"] = system_instruction

            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config if config else None,
            )
            if not response.text:
                raise LLMMalformedOutputError("Gemini returned an empty text response.")
            return response.text
        except Exception as exc:
            self._handle_exception(exc)
            raise

    def generate_structured(
        self,
        prompt: str,
        schema: Type[BaseModel],
        system_instruction: str | None = None,
    ) -> BaseModel:
        try:
            from google.genai import types
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema,
            )
            if system_instruction:
                config.system_instruction = system_instruction

            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )

            if not response.text:
                raise LLMMalformedOutputError("Gemini returned an empty structured response.")

            # Parse and validate with Pydantic
            try:
                data = json.loads(response.text)
                return schema.model_validate(data)
            except (json.JSONDecodeError, ValidationError) as val_err:
                raise LLMMalformedOutputError(
                    f"Failed to validate response against {schema.__name__}: {val_err}"
                )
        except Exception as exc:
            self._handle_exception(exc)
            raise

    def _handle_exception(self, exc: Exception) -> None:
        err_str = str(exc)
        if "401" in err_str or "API_KEY_INVALID" in err_str:
            raise LLMAuthError(f"Gemini API key is invalid or unauthorized: {exc}")
        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            raise LLMRateLimitError(f"Gemini rate limit or quota exceeded: {exc}")
        raise LLMError(f"Gemini API call failed: {exc}")


# ============================================================================
# Mock LLM Client (for offline testing & development)
# ============================================================================

class MockLLMClient(BaseLLMClient):
    """Deterministic Mock LLM client for automated testing and offline fallback."""

    def __init__(self, default_response: str | dict | None = None) -> None:
        self.default_response = default_response
        self.call_history: list[dict[str, Any]] = []

    def generate_text(self, prompt: str, system_instruction: str | None = None) -> str:
        self.call_history.append({"prompt": prompt, "system_instruction": system_instruction})
        if isinstance(self.default_response, str):
            return self.default_response
        return "Mock response for prompt: " + prompt[:30]

    def generate_structured(
        self,
        prompt: str,
        schema: Type[BaseModel],
        system_instruction: str | None = None,
    ) -> BaseModel:
        self.call_history.append({"prompt": prompt, "system_instruction": system_instruction})

        # If custom canned response is provided
        if isinstance(self.default_response, dict):
            return schema.model_validate(self.default_response)
        if isinstance(self.default_response, BaseModel) and isinstance(self.default_response, schema):
            return self.default_response

        # Fallback: construct sensible mock based on schema
        schema_name = schema.__name__
        if schema_name == "ExecutionPlan":
            mock_plan = {
                "goal": prompt,
                "summary": "Mock execution plan to achieve the goal.",
                "steps": [
                    {
                        "step_id": 1,
                        "description": "Gather required information via web search",
                        "tool_name": "web_search",
                        "tool_arguments": {"query": prompt, "max_results": 3},
                        "dependencies": [],
                        "success_criteria": "Search returns relevant web resources.",
                        "status": "pending",
                    },
                    {
                        "step_id": 2,
                        "description": "Create a task in local database",
                        "tool_name": "db_create_task",
                        "tool_arguments": {"title": f"Follow-up: {prompt[:30]}", "priority": "high"},
                        "dependencies": [1],
                        "success_criteria": "Task record created in database.",
                        "status": "pending",
                    },
                ],
                "status": "in_progress",
            }
            return schema.model_validate(mock_plan)

        raise LLMMalformedOutputError(f"MockLLM cannot automatically generate schema for {schema_name}")


# ============================================================================
# LLM Factory
# ============================================================================

def get_llm_client(
    provider: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
) -> BaseLLMClient:
    """Return an active LLM client based on configuration or provider selection.

    Priority:
    1. If provider == "mock": MockLLMClient
    2. If GEMINI_API_KEY is available or provider == "gemini": GeminiLLMClient
    3. Fallback to MockLLMClient for safe offline operation
    """
    selected_provider = (provider or os.getenv("LLM_PROVIDER", "")).lower().strip()

    if selected_provider == "mock":
        return MockLLMClient()

    # Check for Gemini credentials
    active_gemini_key = api_key or os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY
    if active_gemini_key and (selected_provider in ("gemini", "") or not selected_provider):
        try:
            return GeminiLLMClient(
                api_key=active_gemini_key,
                model=model or "gemini-2.5-flash",
            )
        except Exception as exc:
            logger.warning(f"Could not initialize GeminiLLMClient ({exc}). Falling back to MockLLMClient.")
            return MockLLMClient()

    # Default fallback
    logger.info("No external LLM credentials configured. Operating with MockLLMClient.")
    return MockLLMClient()
