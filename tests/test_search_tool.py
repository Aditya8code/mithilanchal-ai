"""Unit tests for the Tavily Web Search Tool.

All external API interactions are mocked to guarantee reliable,
offline, and zero-cost testing.
"""

from unittest.mock import MagicMock, patch
import pytest

from core.tools.search_tool import search_web


# ============================================================================
# 1. Valid Query & Result Structuring
# ============================================================================

def test_search_web_success():
    """Verify successful web search returns standardized results."""
    mock_tavily_response = {
        "results": [
            {
                "title": "Mithila Painting Heritage",
                "url": "https://example.com/mithila-art",
                "content": "Madhubani painting is a style of painting practiced in the Mithila region.",
                "score": 0.98,
            },
            {
                "title": "Darbhanga Cultural Guide",
                "url": "https://example.com/darbhanga",
                "content": "Darbhanga is one of the important districts of Bihar and home to Mithila art.",
                "score": 0.85,
            },
        ]
    }

    with patch("core.tools.search_tool.TavilyClient") as MockClient:
        instance = MockClient.return_value
        instance.search.return_value = mock_tavily_response

        result = search_web(query="Madhubani painting", max_results=2, api_key="tvly-mock-key")

        assert result["success"] is True
        assert result["status"] == "completed"
        assert result["error"] is None
        assert result["requires_approval"] is False

        data = result["data"]
        assert data["query"] == "Madhubani painting"
        assert data["results_count"] == 2
        assert len(data["results"]) == 2
        assert data["results"][0]["title"] == "Mithila Painting Heritage"
        assert data["results"][0]["url"] == "https://example.com/mithila-art"
        assert data["results"][0]["score"] == 0.98


# ============================================================================
# 2. Input Validation Tests
# ============================================================================

def test_search_web_invalid_query():
    """Verify that empty queries or invalid types return structured error."""
    # Empty string
    res1 = search_web(query="   ", api_key="tvly-mock-key")
    assert res1["success"] is False
    assert res1["status"] == "invalid_arguments"
    assert "Search query must be a non-empty string" in res1["error"]

    # Non-string input
    res2 = search_web(query=None, api_key="tvly-mock-key")  # type: ignore
    assert res2["success"] is False
    assert res2["status"] == "invalid_arguments"


def test_search_web_invalid_max_results():
    """Verify that negative or zero max_results returns structured error."""
    res = search_web(query="test", max_results=0, api_key="tvly-mock-key")
    assert res["success"] is False
    assert res["status"] == "invalid_arguments"
    assert "max_results must be a positive integer" in res["error"]


# ============================================================================
# 3. Missing API Key Test
# ============================================================================

def test_search_web_missing_api_key(monkeypatch):
    """Verify error handling when no API key is provided or found in environment."""
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)

    with patch("core.tools.search_tool.TAVILY_API_KEY", None):
        result = search_web(query="Valid query", api_key=None)
        assert result["success"] is False
        assert result["status"] == "error"
        assert "Tavily API key is missing" in result["error"]


# ============================================================================
# 4. API & Network Failure Handling
# ============================================================================

def test_search_web_api_failure():
    """Verify that network drops or API exceptions return structured error without crashing."""
    with patch("core.tools.search_tool.TavilyClient") as MockClient:
        instance = MockClient.return_value
        instance.search.side_effect = ConnectionError("Could not resolve host: api.tavily.com")

        result = search_web(query="Mithila", api_key="tvly-mock-key")

        assert result["success"] is False
        assert result["status"] == "error"
        assert "Web search failed" in result["error"]
        assert result["data"] is None
