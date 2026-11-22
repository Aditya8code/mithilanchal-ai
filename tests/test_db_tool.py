"""Unit tests for the SQLite Task Management Tool.

Runs against an isolated temporary database for each test.
Verifies CRUD operations and Human-in-the-Loop approval enforcement for task deletion.
"""

from pathlib import Path
import pytest

from database.db import initialize_database
from core.tools.db_tool import (
    tool_complete_task,
    tool_create_task,
    tool_delete_task,
    tool_get_task,
    tool_list_tasks,
    tool_update_task,
)


@pytest.fixture
def temp_db(tmp_path: Path) -> str:
    """Initialize a clean temporary database."""
    db_file = tmp_path / "test_tasks.db"
    db_path = str(db_file)
    initialize_database(db_path=db_path)
    return db_path


# ============================================================================
# 1. Create Task Tests
# ============================================================================

def test_tool_create_task_success(temp_db: str):
    """Verify creating a task returns standardized structure."""
    result = tool_create_task(
        title="Explore Madhubani Artists",
        description="Connect with master artisans in Ranti and Jitwarpur villages",
        priority="high",
        due_date="2026-12-05",
        db_path=temp_db,
    )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert result["requires_approval"] is False

    task = result["data"]["task"]
    assert task["id"] == 1
    assert task["title"] == "Explore Madhubani Artists"
    assert task["priority"] == "high"


def test_tool_create_task_invalid_input(temp_db: str):
    """Verify validation when creating tasks."""
    res1 = tool_create_task(title="", db_path=temp_db)
    assert res1["success"] is False
    assert res1["status"] == "invalid_arguments"

    res2 = tool_create_task(title="Valid", priority="bad_priority", db_path=temp_db)
    assert res2["success"] is False
    assert res2["status"] == "invalid_arguments"


# ============================================================================
# 2. List & Get Task Tests
# ============================================================================

def test_tool_list_tasks(temp_db: str):
    """Verify listing and filtering tasks."""
    tool_create_task(title="Task 1", priority="low", db_path=temp_db)
    tool_create_task(title="Task 2", priority="urgent", db_path=temp_db)

    # List all
    all_res = tool_list_tasks(db_path=temp_db)
    assert all_res["success"] is True
    assert all_res["data"]["total_count"] == 2

    # Filter by priority
    urgent_res = tool_list_tasks(priority="urgent", db_path=temp_db)
    assert urgent_res["success"] is True
    assert urgent_res["data"]["total_count"] == 1
    assert urgent_res["data"]["tasks"][0]["title"] == "Task 2"


def test_tool_get_task(temp_db: str):
    """Verify fetching an existing task and handling non-existent ones."""
    create_res = tool_create_task(title="Find Heritage Sites", db_path=temp_db)
    task_id = create_res["data"]["task"]["id"]

    get_res = tool_get_task(task_id=task_id, db_path=temp_db)
    assert get_res["success"] is True
    assert get_res["data"]["task"]["title"] == "Find Heritage Sites"

    # Non-existent task
    not_found = tool_get_task(task_id=999, db_path=temp_db)
    assert not_found["success"] is False
    assert not_found["status"] == "not_found"

    # Invalid task ID
    invalid = tool_get_task(task_id=-1, db_path=temp_db)
    assert invalid["success"] is False
    assert invalid["status"] == "invalid_arguments"


# ============================================================================
# 3. Update & Complete Task Tests
# ============================================================================

def test_tool_update_task(temp_db: str):
    """Verify updating task fields."""
    create_res = tool_create_task(title="Draft Article", db_path=temp_db)
    task_id = create_res["data"]["task"]["id"]

    update_res = tool_update_task(
        task_id=task_id,
        title="Draft Article - Revision 2",
        priority="urgent",
        status="in_progress",
        db_path=temp_db,
    )
    assert update_res["success"] is True
    updated = update_res["data"]["task"]
    assert updated["title"] == "Draft Article - Revision 2"
    assert updated["priority"] == "urgent"
    assert updated["status"] == "in_progress"


def test_tool_complete_task(temp_db: str):
    """Verify complete_task sets status to completed."""
    create_res = tool_create_task(title="Visit Darbhanga Fort", db_path=temp_db)
    task_id = create_res["data"]["task"]["id"]

    complete_res = tool_complete_task(task_id=task_id, db_path=temp_db)
    assert complete_res["success"] is True
    assert complete_res["data"]["task"]["status"] == "completed"


# ============================================================================
# 4. Human Approval Safety Check for Task Deletion
# ============================================================================

def test_tool_delete_task_without_approval_blocked(temp_db: str):
    """Verify that deleting without explicit approval does NOT delete the task."""
    create_res = tool_create_task(title="Critical Project Milestone", db_path=temp_db)
    task_id = create_res["data"]["task"]["id"]

    # Attempt deletion without approval (approved=False)
    delete_res = tool_delete_task(task_id=task_id, approved=False, db_path=temp_db)

    assert delete_res["success"] is False
    assert delete_res["status"] == "approval_required"
    assert delete_res["requires_approval"] is True
    assert "Human approval required" in delete_res["error"]

    # Verify task still exists in DB
    verify_res = tool_get_task(task_id=task_id, db_path=temp_db)
    assert verify_res["success"] is True
    assert verify_res["data"]["task"]["id"] == task_id


def test_tool_delete_task_with_approval_succeeds(temp_db: str):
    """Verify that deleting WITH explicit approval permanently removes the task."""
    create_res = tool_create_task(title="Temporary Task", db_path=temp_db)
    task_id = create_res["data"]["task"]["id"]

    # Execute deletion with approval granted (approved=True)
    delete_res = tool_delete_task(task_id=task_id, approved=True, db_path=temp_db)

    assert delete_res["success"] is True
    assert delete_res["status"] == "completed"
    assert delete_res["requires_approval"] is False
    assert delete_res["data"]["deleted_task_id"] == task_id

    # Verify task is actually gone from DB
    verify_res = tool_get_task(task_id=task_id, db_path=temp_db)
    assert verify_res["success"] is False
    assert verify_res["status"] == "not_found"
