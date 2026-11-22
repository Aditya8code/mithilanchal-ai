"""Unit tests for the MITHILANCHAL AI database layer.

These tests run against an isolated temporary SQLite database created
using pytest's `tmp_path` fixture.
"""

import json
from pathlib import Path
import pytest

from database.db import (
    initialize_database,
    create_task,
    get_task,
    get_all_tasks,
    update_task,
    delete_task,
    create_plan,
    get_plan,
    create_execution_log,
    get_execution_logs,
    VALID_PRIORITIES,
    VALID_TASK_STATUSES,
)
from core.config import validate_config


@pytest.fixture
def temp_db(tmp_path: Path) -> str:
    """Fixture that initializes a clean temporary SQLite database for each test."""
    db_file = tmp_path / "test_mithilanchal.db"
    db_path = str(db_file)
    initialize_database(db_path=db_path)
    return db_path


# ============================================================================
# 1. Database Initialization Tests
# ============================================================================

def test_database_initialization(temp_db: str):
    """Verify that tables are created properly upon initialization."""
    # Running initialize_database again should be idempotent (IF NOT EXISTS)
    initialize_database(db_path=temp_db)

    # Calling get_all_tasks on an empty initialized DB should return an empty list
    tasks = get_all_tasks(db_path=temp_db)
    assert isinstance(tasks, list)
    assert len(tasks) == 0


# ============================================================================
# 2. Task Creation Tests
# ============================================================================

def test_create_task_success(temp_db: str):
    """Verify creating a task with valid fields."""
    task = create_task(
        title="Research Madhubani Art Motifs",
        description="Search for traditional Kohbar and floral motifs in Mithila paintings",
        priority="high",
        status="pending",
        due_date="2026-11-30",
        db_path=temp_db,
    )

    assert task is not None
    assert task["id"] == 1
    assert task["title"] == "Research Madhubani Art Motifs"
    assert task["priority"] == "high"
    assert task["status"] == "pending"
    assert task["due_date"] == "2026-11-30"
    assert "created_at" in task
    assert "updated_at" in task


def test_create_task_defaults(temp_db: str):
    """Verify default priority ('medium') and status ('pending') when omitted."""
    task = create_task(
        title="Quick Reminder",
        db_path=temp_db,
    )
    assert task["priority"] == "medium"
    assert task["status"] == "pending"
    assert task["description"] is None
    assert task["due_date"] is None


def test_create_task_invalid_inputs(temp_db: str):
    """Verify that empty titles, invalid priority, and invalid status raise ValueError."""
    # Empty title
    with pytest.raises(ValueError, match="Task title cannot be empty"):
        create_task(title="   ", db_path=temp_db)

    # Invalid priority
    with pytest.raises(ValueError, match="Invalid priority"):
        create_task(title="Test", priority="super-urgent", db_path=temp_db)

    # Invalid status
    with pytest.raises(ValueError, match="Invalid status"):
        create_task(title="Test", status="done_and_dusted", db_path=temp_db)


# ============================================================================
# 3. Reading Tasks Tests
# ============================================================================

def test_get_task_by_id(temp_db: str):
    """Verify retrieving a specific task by its ID."""
    created = create_task(title="Task A", db_path=temp_db)
    fetched = get_task(created["id"], db_path=temp_db)

    assert fetched is not None
    assert fetched["id"] == created["id"]
    assert fetched["title"] == "Task A"


def test_get_all_tasks_and_filtering(temp_db: str):
    """Verify retrieving all tasks and applying status or priority filters."""
    create_task(title="Task 1", priority="low", status="pending", db_path=temp_db)
    create_task(title="Task 2", priority="high", status="in_progress", db_path=temp_db)
    create_task(title="Task 3", priority="high", status="completed", db_path=temp_db)

    all_tasks = get_all_tasks(db_path=temp_db)
    assert len(all_tasks) == 3

    # Filter by status
    pending_tasks = get_all_tasks(status="pending", db_path=temp_db)
    assert len(pending_tasks) == 1
    assert pending_tasks[0]["title"] == "Task 1"

    # Filter by priority
    high_tasks = get_all_tasks(priority="high", db_path=temp_db)
    assert len(high_tasks) == 2

    # Filter by both
    completed_high = get_all_tasks(status="completed", priority="high", db_path=temp_db)
    assert len(completed_high) == 1
    assert completed_high[0]["title"] == "Task 3"


def test_get_all_tasks_invalid_filter(temp_db: str):
    """Verify error when filtering by an invalid status or priority."""
    with pytest.raises(ValueError, match="Invalid status filter"):
        get_all_tasks(status="nonexistent", db_path=temp_db)

    with pytest.raises(ValueError, match="Invalid priority filter"):
        get_all_tasks(priority="ultra", db_path=temp_db)


# ============================================================================
# 4. Updating Tasks Tests
# ============================================================================

def test_update_task_fields(temp_db: str):
    """Verify partial and full updates to a task."""
    task = create_task(title="Initial Title", priority="low", db_path=temp_db)

    updated = update_task(
        task_id=task["id"],
        title="Updated Title",
        priority="urgent",
        status="completed",
        description="Added details",
        due_date="2026-12-01",
        db_path=temp_db,
    )

    assert updated is not None
    assert updated["title"] == "Updated Title"
    assert updated["priority"] == "urgent"
    assert updated["status"] == "completed"
    assert updated["description"] == "Added details"
    assert updated["due_date"] == "2026-12-01"


def test_update_task_invalid_inputs(temp_db: str):
    """Verify errors when providing invalid values to update_task."""
    task = create_task(title="Valid", db_path=temp_db)

    with pytest.raises(ValueError, match="Task title cannot be empty"):
        update_task(task_id=task["id"], title="   ", db_path=temp_db)

    with pytest.raises(ValueError, match="Invalid priority"):
        update_task(task_id=task["id"], priority="extreme", db_path=temp_db)

    with pytest.raises(ValueError, match="Invalid status"):
        update_task(task_id=task["id"], status="unknown", db_path=temp_db)


def test_update_nonexistent_task(temp_db: str):
    """Verify that updating a non-existent task returns None."""
    result = update_task(task_id=9999, title="Won't work", db_path=temp_db)
    assert result is None


# ============================================================================
# 5. Deleting Tasks Tests
# ============================================================================

def test_delete_task_success(temp_db: str):
    """Verify deleting an existing task returns True and removes the record."""
    task = create_task(title="Temporary Task", db_path=temp_db)
    deleted = delete_task(task["id"], db_path=temp_db)
    assert deleted is True

    # Record should now be gone
    assert get_task(task["id"], db_path=temp_db) is None


def test_delete_nonexistent_task(temp_db: str):
    """Verify deleting a non-existent task returns False."""
    assert delete_task(9999, db_path=temp_db) is False
    assert delete_task(-1, db_path=temp_db) is False


# ============================================================================
# 6. Agent Plan Management Tests
# ============================================================================

def test_create_and_get_plan(temp_db: str):
    """Verify saving a multi-step agent plan and retrieving it."""
    goal = "Plan a Mithila art gallery tour"
    plan_steps = [
        {"step": 1, "action": "search", "query": "Madhubani art galleries in Darbhanga"},
        {"step": 2, "action": "schedule", "duration_hours": 3},
        {"step": 3, "action": "save_tasks", "task_count": 2},
    ]

    plan = create_plan(
        goal=goal,
        plan_json=plan_steps,
        status="in_progress",
        db_path=temp_db,
    )

    assert plan is not None
    assert plan["id"] == 1
    assert plan["goal"] == goal
    assert plan["status"] == "in_progress"

    # Verify retrieved plan
    fetched_plan = get_plan(plan["id"], db_path=temp_db)
    assert fetched_plan is not None
    assert fetched_plan["goal"] == goal
    parsed_json = json.loads(fetched_plan["plan_json"])
    assert len(parsed_json) == 3
    assert parsed_json[0]["action"] == "search"


def test_create_plan_invalid_inputs(temp_db: str):
    """Verify validation when creating plans."""
    with pytest.raises(ValueError, match="Plan goal cannot be empty"):
        create_plan(goal="  ", plan_json="[]", db_path=temp_db)

    with pytest.raises(ValueError, match="Invalid plan status"):
        create_plan(goal="Valid goal", plan_json="[]", status="invalid_status", db_path=temp_db)

    with pytest.raises(ValueError, match="Plan JSON string cannot be empty"):
        create_plan(goal="Valid goal", plan_json="   ", db_path=temp_db)


def test_get_nonexistent_plan(temp_db: str):
    """Verify getting a non-existent plan returns None."""
    assert get_plan(9999, db_path=temp_db) is None
    assert get_plan(-5, db_path=temp_db) is None


# ============================================================================
# 7. Execution Log Management Tests
# ============================================================================

def test_create_and_get_execution_logs(temp_db: str):
    """Verify audit logging of tool executions with inputs, outputs, and status."""
    task = create_task(title="Target Task", db_path=temp_db)
    plan = create_plan(goal="Target Plan", plan_json=[], db_path=temp_db)

    log1 = create_execution_log(
        plan_id=plan["id"],
        task_id=task["id"],
        step_description="Searching web for artist workshops",
        tool_name="tavily_search",
        input_json={"query": "Mithila painting workshops"},
        output_json={"results_count": 5},
        status="success",
        attempt=1,
        db_path=temp_db,
    )

    log2 = create_execution_log(
        plan_id=plan["id"],
        task_id=task["id"],
        step_description="Scheduling artist visit",
        tool_name="schedule_tool",
        input_json={"date": "2026-11-25"},
        output_json={"error": "Time conflict"},
        status="error",
        attempt=1,
        db_path=temp_db,
    )

    assert log1["id"] == 1
    assert log1["tool_name"] == "tavily_search"
    assert log1["status"] == "success"

    # Fetch all logs
    all_logs = get_execution_logs(db_path=temp_db)
    assert len(all_logs) == 2

    # Filter logs by plan_id
    plan_logs = get_execution_logs(plan_id=plan["id"], db_path=temp_db)
    assert len(plan_logs) == 2

    # Filter logs by non-matching task_id
    empty_logs = get_execution_logs(task_id=8888, db_path=temp_db)
    assert len(empty_logs) == 0


def test_create_execution_log_invalid_tool_name(temp_db: str):
    """Verify that an empty tool_name raises ValueError."""
    with pytest.raises(ValueError, match="tool_name cannot be empty"):
        create_execution_log(tool_name="   ", db_path=temp_db)


# ============================================================================
# 8. Error Handling & Edge Cases Tests
# ============================================================================

def test_invalid_task_id_lookups(temp_db: str):
    """Verify handling of invalid or out-of-range task IDs."""
    assert get_task(0, db_path=temp_db) is None
    assert get_task(-10, db_path=temp_db) is None
    assert get_task(999999, db_path=temp_db) is None


def test_config_validation():
    """Verify that Phase 1 config validation succeeds without requiring AI keys."""
    config = validate_config(require_ai_keys=False)
    assert "db_path" in config
    assert "app_env" in config
    assert "log_level" in config
    assert config["app_env"] in {"development", "testing", "production"}
