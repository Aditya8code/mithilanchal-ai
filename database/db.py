"""Database operations module for MITHILANCHAL AI.

This module provides thread-safe, parameterized SQLite helper functions
for managing tasks, execution logs, and agent plans.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sqlite3
from typing import Any, Generator

from core.config import get_db_path

logger = logging.getLogger(__name__)

# Valid choices for task fields
VALID_PRIORITIES = {"low", "medium", "high", "urgent"}
VALID_TASK_STATUSES = {"pending", "in_progress", "completed", "cancelled"}
VALID_PLAN_STATUSES = {"pending", "in_progress", "completed", "failed", "cancelled"}

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def _current_timestamp() -> str:
    """Return the current UTC timestamp formatted as ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    """Convert a sqlite3.Row instance to a standard Python dictionary."""
    if row is None:
        return None
    return dict(row)


@contextmanager
def get_connection(db_path: str | None = None) -> Generator[sqlite3.Connection, None, None]:
    """Provide a transactional SQLite database connection context.

    Enables foreign keys and uses sqlite3.Row for dictionary-like access.
    Automatically commits on success or rolls back on exception.
    """
    target_path = db_path if db_path is not None else get_db_path()

    # Ensure parent directory exists for file-based databases
    if target_path != ":memory:":
        parent_dir = Path(target_path).parent
        if not parent_dir.exists():
            parent_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(target_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception as exc:
        conn.rollback()
        logger.error(f"Database transaction rolled back due to error: {exc}")
        raise
    finally:
        conn.close()


def initialize_database(db_path: str | None = None) -> None:
    """Initialize the SQLite database using the schema.sql file.

    Creates tables and indexes if they do not already exist.
    """
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Schema file not found at: {SCHEMA_PATH}")

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)
        logger.info(f"Database initialized successfully at {db_path or get_db_path()}")


# ============================================================================
# Task Management Functions
# ============================================================================

def create_task(
    title: str,
    description: str | None = None,
    priority: str = "medium",
    status: str = "pending",
    due_date: str | None = None,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Create a new task in the database.

    Args:
        title: Short, descriptive task title (required).
        description: Detailed task instructions or context.
        priority: One of 'low', 'medium', 'high', 'urgent'.
        status: One of 'pending', 'in_progress', 'completed', 'cancelled'.
        due_date: Target completion date string (e.g. YYYY-MM-DD).
        db_path: Optional custom path to SQLite DB.

    Returns:
        dict: The newly created task record.
    """
    if not title or not title.strip():
        raise ValueError("Task title cannot be empty.")

    priority_clean = priority.strip().lower()
    if priority_clean not in VALID_PRIORITIES:
        raise ValueError(
            f"Invalid priority '{priority}'. Allowed: {', '.join(sorted(VALID_PRIORITIES))}"
        )

    status_clean = status.strip().lower()
    if status_clean not in VALID_TASK_STATUSES:
        raise ValueError(
            f"Invalid status '{status}'. Allowed: {', '.join(sorted(VALID_TASK_STATUSES))}"
        )

    now = _current_timestamp()

    query = """
        INSERT INTO tasks (title, description, priority, status, due_date, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?);
    """

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            query,
            (title.strip(), description, priority_clean, status_clean, due_date, now, now),
        )
        task_id = cursor.lastrowid

    created_task = get_task(task_id, db_path=db_path)
    if created_task is None:
        raise RuntimeError("Failed to retrieve task immediately after creation.")
    return created_task


def get_task(task_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Retrieve a single task by its primary key ID.

    Returns:
        dict if found, None otherwise.
    """
    if not isinstance(task_id, int) or task_id <= 0:
        return None

    query = "SELECT * FROM tasks WHERE id = ?;"
    with get_connection(db_path) as conn:
        row = conn.execute(query, (task_id,)).fetchone()
        return row_to_dict(row)


def get_all_tasks(
    status: str | None = None,
    priority: str | None = None,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve all tasks with optional filtering by status or priority."""
    conditions: list[str] = []
    params: list[Any] = []

    if status:
        status_clean = status.strip().lower()
        if status_clean not in VALID_TASK_STATUSES:
            raise ValueError(f"Invalid status filter: '{status}'")
        conditions.append("status = ?")
        params.append(status_clean)

    if priority:
        priority_clean = priority.strip().lower()
        if priority_clean not in VALID_PRIORITIES:
            raise ValueError(f"Invalid priority filter: '{priority}'")
        conditions.append("priority = ?")
        params.append(priority_clean)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"SELECT * FROM tasks {where_clause} ORDER BY id ASC;"

    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(row) for row in rows]


def update_task(
    task_id: int,
    title: str | None = None,
    description: str | None = None,
    priority: str | None = None,
    status: str | None = None,
    due_date: str | None = None,
    db_path: str | None = None,
) -> dict[str, Any] | None:
    """Update fields on an existing task.

    Only provided non-None parameters are updated.
    Returns:
        dict of updated task, or None if task was not found.
    """
    existing = get_task(task_id, db_path=db_path)
    if existing is None:
        return None

    updates: list[str] = []
    params: list[Any] = []

    if title is not None:
        if not title.strip():
            raise ValueError("Task title cannot be empty.")
        updates.append("title = ?")
        params.append(title.strip())

    if description is not None:
        updates.append("description = ?")
        params.append(description)

    if priority is not None:
        priority_clean = priority.strip().lower()
        if priority_clean not in VALID_PRIORITIES:
            raise ValueError(f"Invalid priority '{priority}'")
        updates.append("priority = ?")
        params.append(priority_clean)

    if status is not None:
        status_clean = status.strip().lower()
        if status_clean not in VALID_TASK_STATUSES:
            raise ValueError(f"Invalid status '{status}'")
        updates.append("status = ?")
        params.append(status_clean)

    if due_date is not None:
        updates.append("due_date = ?")
        params.append(due_date)

    if not updates:
        return existing

    updates.append("updated_at = ?")
    params.append(_current_timestamp())

    params.append(task_id)
    query = f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?;"

    with get_connection(db_path) as conn:
        conn.execute(query, tuple(params))

    return get_task(task_id, db_path=db_path)


def delete_task(task_id: int, db_path: str | None = None) -> bool:
    """Delete a task by ID.

    Returns:
        bool: True if a task was deleted, False if no task existed with that ID.
    """
    if not isinstance(task_id, int) or task_id <= 0:
        return False

    query = "DELETE FROM tasks WHERE id = ?;"
    with get_connection(db_path) as conn:
        cursor = conn.execute(query, (task_id,))
        return cursor.rowcount > 0


# ============================================================================
# Agent Plan Management Functions
# ============================================================================

def create_plan(
    goal: str,
    plan_json: str | dict | list,
    status: str = "in_progress",
    db_path: str | None = None,
) -> dict[str, Any]:
    """Store an agent's multi-step plan in the database.

    Args:
        goal: The user goal the plan is designed to achieve.
        plan_json: A JSON string or Python dict/list representing the structured steps.
        status: Plan status ('pending', 'in_progress', 'completed', 'failed', 'cancelled').
        db_path: Optional custom path to SQLite DB.

    Returns:
        dict: The newly created plan record.
    """
    if not goal or not goal.strip():
        raise ValueError("Plan goal cannot be empty.")

    status_clean = status.strip().lower()
    if status_clean not in VALID_PLAN_STATUSES:
        raise ValueError(
            f"Invalid plan status '{status}'. Allowed: {', '.join(sorted(VALID_PLAN_STATUSES))}"
        )

    # Normalize plan_json to a serialized string
    if isinstance(plan_json, (dict, list)):
        plan_str = json.dumps(plan_json)
    elif isinstance(plan_json, str):
        if not plan_json.strip():
            raise ValueError("Plan JSON string cannot be empty.")
        plan_str = plan_json
    else:
        raise TypeError("plan_json must be a string, dict, or list.")

    now = _current_timestamp()
    query = """
        INSERT INTO agent_plans (goal, plan_json, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?);
    """

    with get_connection(db_path) as conn:
        cursor = conn.execute(query, (goal.strip(), plan_str, status_clean, now, now))
        plan_id = cursor.lastrowid

    plan = get_plan(plan_id, db_path=db_path)
    if plan is None:
        raise RuntimeError("Failed to retrieve plan immediately after creation.")
    return plan


def get_plan(plan_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Retrieve an agent plan by its primary key ID."""
    if not isinstance(plan_id, int) or plan_id <= 0:
        return None

    query = "SELECT * FROM agent_plans WHERE id = ?;"
    with get_connection(db_path) as conn:
        row = conn.execute(query, (plan_id,)).fetchone()
        return row_to_dict(row)


# ============================================================================
# Execution Log Management Functions
# ============================================================================

def create_execution_log(
    plan_id: int | None = None,
    task_id: int | None = None,
    step_description: str | None = None,
    tool_name: str = "",
    input_json: str | dict | None = None,
    output_json: str | dict | None = None,
    status: str = "success",
    attempt: int = 1,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Record an action, tool execution, or verification step in the audit trail.

    Args:
        plan_id: ID of the parent plan (optional).
        task_id: ID of the related task (optional).
        step_description: Plain-text explanation of the step.
        tool_name: Name of the tool executed (e.g. 'tavily_search', 'sqlite_create_task').
        input_json: Tool call inputs (string or dict).
        output_json: Tool call result or error message (string or dict).
        status: Result status (e.g. 'started', 'success', 'error', 'waiting_approval').
        attempt: Attempt counter for bounded retries (default 1).
        db_path: Optional custom path to SQLite DB.

    Returns:
        dict: The newly created execution log record.
    """
    if not tool_name or not tool_name.strip():
        raise ValueError("tool_name cannot be empty.")

    if isinstance(input_json, (dict, list)):
        in_str = json.dumps(input_json)
    else:
        in_str = input_json

    if isinstance(output_json, (dict, list)):
        out_str = json.dumps(output_json)
    else:
        out_str = output_json

    now = _current_timestamp()
    query = """
        INSERT INTO execution_logs (
            plan_id, task_id, step_description, tool_name,
            input_json, output_json, status, attempt, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
    """

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            query,
            (
                plan_id,
                task_id,
                step_description,
                tool_name.strip(),
                in_str,
                out_str,
                status.strip(),
                attempt,
                now,
            ),
        )
        log_id = cursor.lastrowid

    query_get = "SELECT * FROM execution_logs WHERE id = ?;"
    with get_connection(db_path) as conn:
        row = conn.execute(query_get, (log_id,)).fetchone()
        log_record = row_to_dict(row)
        if log_record is None:
            raise RuntimeError("Failed to retrieve execution log immediately after creation.")
        return log_record


def get_execution_logs(
    plan_id: int | None = None,
    task_id: int | None = None,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve execution logs, optionally filtered by plan_id or task_id.

    Returns logs in chronological order (id ASC).
    """
    conditions: list[str] = []
    params: list[Any] = []

    if plan_id is not None:
        conditions.append("plan_id = ?")
        params.append(plan_id)

    if task_id is not None:
        conditions.append("task_id = ?")
        params.append(task_id)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"SELECT * FROM execution_logs {where_clause} ORDER BY id ASC;"

    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(row) for row in rows]
