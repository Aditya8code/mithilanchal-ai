"""Configuration loader and validator for MITHILANCHAL AI.

This module loads environment variables from a .env file (if present)
and provides safe defaults and configuration accessors without hardcoding secrets.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Determine base directory (project root: mithilanchal-ai)
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env file if it exists
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE)
else:
    load_dotenv()  # Fallback to default search

# Environment settings
APP_ENV: str = os.getenv("APP_ENV", "development").lower()
DB_PATH: str = os.getenv("MITHILANCHAL_DB_PATH", "mithilanchal.db")
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

# Optional AI & Tool API Keys (to be utilized in subsequent phases)
TAVILY_API_KEY: str | None = os.getenv("TAVILY_API_KEY")
GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY")
OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY")


def get_db_path() -> str:
    """Return the configured path to the SQLite database.

    If the DB_PATH is a relative path, resolve it relative to the project root.
    """
    path = Path(os.getenv("MITHILANCHAL_DB_PATH", DB_PATH))
    if not path.is_absolute():
        path = BASE_DIR / path
    return str(path)


def validate_config(require_ai_keys: bool = False) -> dict:
    """Validate application configuration values.

    Args:
        require_ai_keys: If True, asserts that at least one LLM key and Tavily key exist.
                         Kept False for Phase 1.

    Returns:
        dict: A dictionary of active configuration settings.

    Raises:
        ValueError: If a required configuration parameter is invalid or missing.
    """
    valid_envs = {"development", "testing", "production"}
    if APP_ENV not in valid_envs:
        raise ValueError(
            f"Invalid APP_ENV: '{APP_ENV}'. Allowed values are: {', '.join(sorted(valid_envs))}"
        )

    valid_log_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    if LOG_LEVEL not in valid_log_levels:
        raise ValueError(
            f"Invalid LOG_LEVEL: '{LOG_LEVEL}'. Allowed values are: {', '.join(sorted(valid_log_levels))}"
        )

    db_path = get_db_path()
    if not db_path:
        raise ValueError("Database path cannot be empty.")

    if require_ai_keys:
        if not (GEMINI_API_KEY or OPENAI_API_KEY):
            raise ValueError(
                "Missing LLM API Key: please set either GEMINI_API_KEY or OPENAI_API_KEY in .env"
            )
        if not TAVILY_API_KEY:
            raise ValueError(
                "Missing TAVILY_API_KEY: please set TAVILY_API_KEY in .env for web search."
            )

    return {
        "app_env": APP_ENV,
        "db_path": db_path,
        "log_level": LOG_LEVEL,
        "has_gemini_key": bool(GEMINI_API_KEY),
        "has_openai_key": bool(OPENAI_API_KEY),
        "has_tavily_key": bool(TAVILY_API_KEY),
    }
