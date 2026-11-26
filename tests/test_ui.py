"""Unit and integration tests for the Streamlit UI and dashboard components.

All tests run headless without requiring browser interaction or paid API keys.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from core.engine import AgentState, ExecutionEngine
from core.llm import MockLLMClient
from database.db import initialize_database
from ui.dashboard import _sync_engine_to_session, init_session_state


@pytest.fixture
def temp_db(tmp_path: Path) -> str:
    db_file = tmp_path / "test_ui.db"
    db_path = str(db_file)
    initialize_database(db_path=db_path)
    return db_path


def test_ui_imports():
    """Verify all UI modules can be imported cleanly."""
    import streamlit_app
    import ui.components
    import ui.dashboard

    assert hasattr(streamlit_app, "main")
    assert hasattr(ui.dashboard, "render_dashboard")
    assert hasattr(ui.components, "render_header")


def test_sync_engine_to_session(temp_db: str):
    """Verify engine state is mapped accurately to session state keys."""
    mock_plan = {
        "goal": "Test goal sync",
        "summary": "Plan summary",
        "steps": [
            {
                "step_id": 1,
                "description": "Step 1",
                "tool_name": "db_create_task",
                "tool_arguments": {"title": "Task 1", "db_path": temp_db},
                "dependencies": [],
                "success_criteria": "Done",
                "status": "pending",
            }
        ],
        "status": "in_progress",
    }

    engine = ExecutionEngine(llm_client=MockLLMClient(default_response=mock_plan), db_path=temp_db)
    engine.start("Test goal sync", db_path=temp_db)

    # Mock st.session_state with a standard dict
    with patch("ui.dashboard.st") as mock_st:
        session_mock = {}
        mock_st.session_state = session_mock

        _sync_engine_to_session(engine)

        assert session_mock["agent_state"] == "COMPLETED"
        assert session_mock["current_plan"] is not None
        assert session_mock["current_plan"]["goal"] == "Test goal sync"
        assert session_mock["execution_summary"] is not None
        assert session_mock["execution_summary"]["final_state"] == "COMPLETED"


def test_hitl_approval_state_sync(temp_db: str):
    """Verify approval request details are synced properly when waiting for approval."""
    mock_plan = {
        "goal": "Test approval sync",
        "summary": "Plan",
        "steps": [
            {
                "step_id": 1,
                "description": "Delete item",
                "tool_name": "db_delete_task",
                "tool_arguments": {"task_id": 1, "db_path": temp_db},
                "dependencies": [],
                "success_criteria": "Deleted",
                "status": "pending",
            }
        ],
        "status": "in_progress",
    }

    engine = ExecutionEngine(llm_client=MockLLMClient(default_response=mock_plan), db_path=temp_db)
    engine.start("Test approval sync", db_path=temp_db)

    with patch("ui.dashboard.st") as mock_st:
        session_mock = {}
        mock_st.session_state = session_mock

        _sync_engine_to_session(engine)

        assert session_mock["agent_state"] == "WAITING_FOR_APPROVAL"
        assert session_mock["pending_approval"] is not None
        assert session_mock["pending_approval"]["tool_name"] == "db_delete_task"
