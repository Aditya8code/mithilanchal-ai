"""Tavily Web Search Tool for MITHILANCHAL AI.

Provides real-time web search capabilities using the official Tavily Python SDK.
Reads credentials from the environment, validates inputs, and returns
standardized, structured outputs with graceful error handling.
"""

import logging
import os
from typing import Any

from tavily import (
    BadRequestError,
    InvalidAPIKeyError,
    MissingAPIKeyError,
    TavilyClient,
    UsageLimitExceededError,
)

from core.config import TAVILY_API_KEY

logger = logging.getLogger(__name__)


def _mask_secret(text: str, secret: str | None) -> str:
    """Mask any sensitive key that might accidentally appear in error messages."""
    if secret and secret in text:
        masked = secret[:5] + "***" + secret[-4:] if len(secret) > 9 else "***"
        return text.replace(secret, masked)
    return text


def search_web(
    query: str,
    max_results: int = 5,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Execute a web search using the Tavily Search API.

    Args:
        query: Search keywords or question in natural language (required).
        max_results: Maximum number of search results to return (default 5, min 1, max 20).
        api_key: Optional explicit Tavily API key override (for testing).

    Returns:
        dict: Standardized result structure:
            {
                "success": bool,
                "status": "completed" | "error" | "invalid_arguments",
                "data": {"query": str, "results_count": int, "results": list} | None,
                "error": str | None,
                "requires_approval": False
            }
    """
    # 1. Input Validation
    if not isinstance(query, str) or not query.strip():
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "Search query must be a non-empty string.",
            "requires_approval": False,
        }

    query_clean = query.strip()

    if not isinstance(max_results, int) or max_results < 1:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "max_results must be a positive integer greater than or equal to 1.",
            "requires_approval": False,
        }

    # Clamp to reasonable bounds
    max_results = min(max_results, 20)

    # 2. Key Resolution
    active_key = api_key or os.getenv("TAVILY_API_KEY") or TAVILY_API_KEY
    if not active_key or not active_key.strip():
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": "Tavily API key is missing. Set TAVILY_API_KEY in your .env file.",
            "requires_approval": False,
        }

    # 3. Execution
    try:
        client = TavilyClient(api_key=active_key.strip())
        response = client.search(
            query=query_clean,
            max_results=max_results,
        )

        raw_results = response.get("results", []) if isinstance(response, dict) else []
        structured_results: list[dict[str, Any]] = []

        for item in raw_results:
            structured_results.append({
                "title": item.get("title", "Untitled"),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
                "score": item.get("score"),
            })

        return {
            "success": True,
            "status": "completed",
            "data": {
                "query": query_clean,
                "results_count": len(structured_results),
                "results": structured_results,
            },
            "error": None,
            "requires_approval": False,
        }

    except (MissingAPIKeyError, InvalidAPIKeyError) as auth_err:
        err_msg = _mask_secret(str(auth_err), active_key)
        logger.warning(f"Tavily authentication error: {err_msg}")
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": f"Tavily authentication failed: {err_msg}",
            "requires_approval": False,
        }

    except UsageLimitExceededError as limit_err:
        logger.warning(f"Tavily usage limit exceeded: {limit_err}")
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": "Tavily search rate limit or monthly quota exceeded.",
            "requires_approval": False,
        }

    except BadRequestError as bad_req:
        err_msg = _mask_secret(str(bad_req), active_key)
        logger.warning(f"Tavily bad request: {err_msg}")
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": f"Tavily rejected search parameters: {err_msg}",
            "requires_approval": False,
        }

    except Exception as exc:
        err_msg = _mask_secret(str(exc), active_key)
        logger.error(f"Unexpected error during Tavily web search: {err_msg}")
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": f"Web search failed due to an unexpected error: {err_msg}",
            "requires_approval": False,
        }
