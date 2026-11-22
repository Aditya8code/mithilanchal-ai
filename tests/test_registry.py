"""Unit tests for the Central Tool Registry.

Verifies tool registration, listing, parameter validation, dispatching,
and Human-in-the-Loop safety approval enforcement.
"""

from pathlib import Path
import pytest

from database.db import initialize_database
from core.tools.registry import ToolMetadata, ToolRegistry, registry


@pytest.fixture
def temp_db(tmp_path: Path) -> str:
    """Initialize a clean temporary database."""
    db_file = tmp_path / "test_registry.db"
    db_path = str(db_file)
    initialize_database(db_path=db_path)
    return db_path


# ============================================================================
# 1. Tool Registration & Listing
# ============================================================================

def test_registry_contains_default_tools():
    """Verify that all default Phase 2 tools are registered in the global registry."""
    tools = registry.list_tools()
    tool_names = {t["name"] for t in tools}

    expected_tools = {
        "web_search",
        "db_create_task",
        "db_list_tasks",
        "db_get_task",
        "db_update_task",
        "db_complete_task",
        "db_delete_task",
        "generate_schedule",
    }
    assert expected_tools.issubset(tool_names)


def test_custom_tool_registration():
    """Verify registering a custom tool into a new registry instance."""
    reg = ToolRegistry()

    metadata = ToolMetadata(
        name="echo_tool",
        description="Echoes back user message",
        category="utility",
        requires_approval=False,
        parameters={
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
        },
        func=lambda message: {"echo": message},
    )

    reg.register(metadata)
    assert reg.get("echo_tool") is not None
    assert len(reg.list_tools()) == 1


# ============================================================================
# 2. Dispatching & Argument Validation
# ============================================================================

def test_dispatch_valid_tool(temp_db: str):
    """Verify dispatching a tool with valid arguments."""
    result = registry.dispatch(
        name="db_create_task",
        arguments={"title": "Attend Madhubani Workshop", "priority": "high", "db_path": temp_db},
    )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert result["data"]["task"]["title"] == "Attend Madhubani Workshop"


def test_dispatch_missing_required_arguments():
    """Verify dispatch rejects calls missing required parameters."""
    result = registry.dispatch(
        name="db_create_task",
        arguments={},  # 'title' is required
    )

    assert result["success"] is False
    assert result["status"] == "invalid_arguments"
    assert "Missing required argument: 'title'" in result["error"]


def test_dispatch_unknown_tool():
    """Verify dispatch returns structured error for non-existent tool."""
    result = registry.dispatch(
        name="non_existent_tool_xyz",
        arguments={},
    )

    assert result["success"] is False
    assert result["status"] == "not_found"
    assert "not registered" in result["error"]


# ============================================================================
# 3. Human Approval Enforcement in Registry
# ============================================================================

def test_dispatch_approval_required_blocked_when_unapproved(temp_db: str):
    """Verify that sensitive tools (db_delete_task) cannot execute without approval=True."""
    # First create a task
    create_res = registry.dispatch(
        name="db_create_task",
        arguments={"title": "To be deleted", "db_path": temp_db},
    )
    task_id = create_res["data"]["task"]["id"]

    # Try deleting without approval
    delete_res = registry.dispatch(
        name="db_delete_task",
        arguments={"task_id": task_id, "db_path": temp_db},
        approved=False,
    )

    assert delete_res["success"] is False
    assert delete_res["status"] == "approval_required"
    assert delete_res["requires_approval"] is True
    assert "Human approval required" in delete_res["error"]

    # Verify task was NOT deleted
    get_res = registry.dispatch(
        name="db_get_task",
        arguments={"task_id": task_id, "db_path": temp_db},
    )
    assert get_res["success"] is True
    assert get_res["data"]["task"]["id"] == task_id


def test_dispatch_approval_granted_executes_successfully(temp_db: str):
    """Verify that sensitive tools execute when approval=True is explicitly passed."""
    # First create a task
    create_res = registry.dispatch(
        name="db_create_task",
        arguments={"title": "Will be deleted", "db_path": temp_db},
    )
    task_id = create_res["data"]["task"]["id"]

    # Delete with approval=True
    delete_res = registry.dispatch(
        name="db_delete_task",
        arguments={"task_id": task_id, "db_path": temp_db},
        approved=True,
    )

    assert delete_res["success"] is True
    assert delete_res["status"] == "completed"
    assert delete_res["requires_approval"] is False

    # Verify task was deleted
    get_res = registry.dispatch(
        name="db_get_task",
        arguments={"task_id": task_id, "db_path": temp_db},
    )
    assert get_res["success"] is False
    assert get_res["status"] == "not_found"
