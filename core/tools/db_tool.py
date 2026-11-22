"""SQLite Task Management Tool for MITHILANCHAL AI.

Wraps the Phase 1 database layer in standardized agent-ready tool functions.
Enforces validation, structured outcomes, and human-in-the-loop safety
checks for destructive operations like task deletion.
"""

import logging
from typing import Any

from database.db import (
    create_task as db_create_task,
    delete_task as db_delete_task,
    get_all_tasks as db_get_all_tasks,
    get_task as db_get_task,
    update_task as db_update_task,
)

logger = logging.getLogger(__name__)


def tool_create_task(
    title: str,
    description: str | None = None,
    priority: str = "medium",
    due_date: str | None = None,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Create a new task in the database.

    Args:
        title: Short descriptive title of the task (required).
        description: Detailed context or steps for the task.
        priority: 'low', 'medium', 'high', or 'urgent' (default: 'medium').
        due_date: Target deadline string (e.g. YYYY-MM-DD).
        db_path: Optional custom database path (used in tests).
    """
    if not isinstance(title, str) or not title.strip():
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "Task title must be a non-empty string.",
            "requires_approval": False,
        }

    try:
        new_task = db_create_task(
            title=title.strip(),
            description=description.strip() if isinstance(description, str) else description,
            priority=priority,
            status="pending",
            due_date=due_date,
            db_path=db_path,
        )
        return {
            "success": True,
            "status": "completed",
            "data": {"task": new_task},
            "error": None,
            "requires_approval": False,
        }
    except ValueError as val_err:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": str(val_err),
            "requires_approval": False,
        }
    except Exception as exc:
        logger.error(f"Error creating task: {exc}")
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": f"Failed to create task: {exc}",
            "requires_approval": False,
        }


def tool_list_tasks(
    status: str | None = None,
    priority: str | None = None,
    db_path: str | None = None,
) -> dict[str, Any]:
    """List tasks from the database with optional filtering.

    Args:
        status: Optional filter ('pending', 'in_progress', 'completed', 'cancelled').
        priority: Optional filter ('low', 'medium', 'high', 'urgent').
        db_path: Optional custom database path.
    """
    try:
        tasks = db_get_all_tasks(status=status, priority=priority, db_path=db_path)
        return {
            "success": True,
            "status": "completed",
            "data": {
                "total_count": len(tasks),
                "tasks": tasks,
                "filters_applied": {
                    "status": status,
                    "priority": priority,
                },
            },
            "error": None,
            "requires_approval": False,
        }
    except ValueError as val_err:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": str(val_err),
            "requires_approval": False,
        }
    except Exception as exc:
        logger.error(f"Error listing tasks: {exc}")
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": f"Failed to retrieve tasks: {exc}",
            "requires_approval": False,
        }


def tool_get_task(task_id: int, db_path: str | None = None) -> dict[str, Any]:
    """Retrieve details for a single task by ID.

    Args:
        task_id: Integer identifier of the task (required).
        db_path: Optional custom database path.
    """
    if not isinstance(task_id, int) or task_id <= 0:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "task_id must be a positive integer.",
            "requires_approval": False,
        }

    try:
        task = db_get_task(task_id, db_path=db_path)
        if task is None:
            return {
                "success": False,
                "status": "not_found",
                "data": None,
                "error": f"Task with id {task_id} not found.",
                "requires_approval": False,
            }

        return {
            "success": True,
            "status": "completed",
            "data": {"task": task},
            "error": None,
            "requires_approval": False,
        }
    except Exception as exc:
        logger.error(f"Error fetching task #{task_id}: {exc}")
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": f"Failed to get task: {exc}",
            "requires_approval": False,
        }


def tool_update_task(
    task_id: int,
    title: str | None = None,
    description: str | None = None,
    priority: str | None = None,
    status: str | None = None,
    due_date: str | None = None,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Update fields of an existing task.

    Args:
        task_id: Integer identifier of the task (required).
        title: New title (optional).
        description: New description (optional).
        priority: New priority ('low', 'medium', 'high', 'urgent').
        status: New status ('pending', 'in_progress', 'completed', 'cancelled').
        due_date: New deadline string.
        db_path: Optional custom database path.
    """
    if not isinstance(task_id, int) or task_id <= 0:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "task_id must be a positive integer.",
            "requires_approval": False,
        }

    try:
        existing = db_get_task(task_id, db_path=db_path)
        if existing is None:
            return {
                "success": False,
                "status": "not_found",
                "data": None,
                "error": f"Task with id {task_id} not found.",
                "requires_approval": False,
            }

        updated = db_update_task(
            task_id=task_id,
            title=title,
            description=description,
            priority=priority,
            status=status,
            due_date=due_date,
            db_path=db_path,
        )

        return {
            "success": True,
            "status": "completed",
            "data": {"task": updated},
            "error": None,
            "requires_approval": False,
        }
    except ValueError as val_err:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": str(val_err),
            "requires_approval": False,
        }
    except Exception as exc:
        logger.error(f"Error updating task #{task_id}: {exc}")
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": f"Failed to update task: {exc}",
            "requires_approval": False,
        }


def tool_complete_task(task_id: int, db_path: str | None = None) -> dict[str, Any]:
    """Mark a task as completed.

    Args:
        task_id: Integer identifier of the task (required).
        db_path: Optional custom database path.
    """
    return tool_update_task(task_id=task_id, status="completed", db_path=db_path)


def tool_delete_task(
    task_id: int,
    approved: bool = False,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Delete a task from the database.

    CRITICAL SAFETY REQUIREMENT:
    Deleting a task is a destructive operation and requires explicit human confirmation.
    If 'approved' is False, the task is NOT deleted, and an approval_required response is returned.

    Args:
        task_id: Integer identifier of the task to delete.
        approved: Explicit human approval flag.
        db_path: Optional custom database path.
    """
    if not isinstance(task_id, int) or task_id <= 0:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "task_id must be a positive integer.",
            "requires_approval": False,
        }

    # Verify task existence
    existing = db_get_task(task_id, db_path=db_path)
    if existing is None:
        return {
            "success": False,
            "status": "not_found",
            "data": None,
            "error": f"Task with id {task_id} not found.",
            "requires_approval": False,
        }

    # SAFETY CHECK: If approval is not granted, block execution and request confirmation
    if not approved:
        return {
            "success": False,
            "status": "approval_required",
            "data": {
                "action": "delete_task",
                "task_id": task_id,
                "task_title": existing.get("title"),
                "priority": existing.get("priority"),
                "status": existing.get("status"),
                "warning": "Task deletion is permanent and cannot be undone.",
            },
            "error": "Human approval required to delete this task.",
            "requires_approval": True,
        }

    # Approval explicitly granted: proceed with deletion
    try:
        deleted = db_delete_task(task_id, db_path=db_path)
        if deleted:
            return {
                "success": True,
                "status": "completed",
                "data": {
                    "deleted_task_id": task_id,
                    "deleted_title": existing.get("title"),
                    "message": f"Task #{task_id} was successfully deleted.",
                },
                "error": None,
                "requires_approval": False,
            }
        else:
            return {
                "success": False,
                "status": "not_found",
                "data": None,
                "error": f"Task with id {task_id} could not be deleted.",
                "requires_approval": False,
            }
    except Exception as exc:
        logger.error(f"Error deleting task #{task_id}: {exc}")
        return {
            "success": False,
            "status": "error",
            "data": None,
            "error": f"Failed to delete task: {exc}",
            "requires_approval": False,
        }
