"""Central Tool Registry for MITHILANCHAL AI.

Provides registration, discovery, parameter validation, safety enforcement,
and dispatching for all tools accessible by the agent.
"""

from dataclasses import dataclass, field
import inspect
import logging
from typing import Any, Callable

from core.tools.db_tool import (
    tool_complete_task,
    tool_create_task,
    tool_delete_task,
    tool_get_task,
    tool_list_tasks,
    tool_update_task,
)
from core.tools.schedule_tool import generate_schedule
from core.tools.search_tool import search_web

logger = logging.getLogger(__name__)


@dataclass
class ToolMetadata:
    """Metadata defining a registered agent tool."""

    name: str
    description: str
    category: str
    parameters: dict[str, Any]
    requires_approval: bool = False
    func: Callable[..., dict[str, Any]] = field(repr=False, default=lambda: {})


class ToolRegistry:
    """Central registry and dispatcher for all agent tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolMetadata] = {}

    def register(self, metadata: ToolMetadata) -> None:
        """Register a new tool in the registry."""
        if not metadata.name or not metadata.name.strip():
            raise ValueError("Tool name cannot be empty.")
        if not callable(metadata.func):
            raise TypeError(f"Tool handler for '{metadata.name}' must be callable.")

        self._tools[metadata.name] = metadata
        logger.info(f"Registered tool: '{metadata.name}' (Category: {metadata.category}, Approval: {metadata.requires_approval})")

    def get(self, name: str) -> ToolMetadata | None:
        """Retrieve tool metadata by tool name."""
        return self._tools.get(name)

    def list_tools(self) -> list[dict[str, Any]]:
        """List metadata for all currently registered tools."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "category": tool.category,
                "requires_approval": tool.requires_approval,
                "parameters": tool.parameters,
            }
            for tool in self._tools.values()
        ]

    def dispatch(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
        approved: bool = False,
    ) -> dict[str, Any]:
        """Dispatch a tool invocation safely with validation and approval enforcement.

        Args:
            name: The registered tool name to execute.
            arguments: Dictionary of arguments matching the tool's parameter schema.
            approved: Explicit human approval flag for sensitive operations.

        Returns:
            dict: Standardized result format:
                {
                    "success": bool,
                    "status": "completed" | "approval_required" | "invalid_arguments" | "not_found" | "error",
                    "data": Any,
                    "error": str | None,
                    "requires_approval": bool
                }
        """
        # 1. Tool Existence Check
        tool = self.get(name)
        if tool is None:
            return {
                "success": False,
                "status": "not_found",
                "data": None,
                "error": f"Tool '{name}' is not registered in the tool registry.",
                "requires_approval": False,
            }

        # 2. Argument Format Check
        args = arguments if isinstance(arguments, dict) else {}

        # 3. Required Parameter Validation
        required_params = tool.parameters.get("required", [])
        for param in required_params:
            if param not in args or args[param] is None:
                return {
                    "success": False,
                    "status": "invalid_arguments",
                    "data": None,
                    "error": f"Missing required argument: '{param}' for tool '{name}'.",
                    "requires_approval": False,
                }

        # 4. Human-In-The-Loop Approval Enforcement
        if tool.requires_approval and not approved:
            logger.warning(f"Execution of sensitive tool '{name}' blocked: pending human approval.")
            return {
                "success": False,
                "status": "approval_required",
                "data": {
                    "tool_name": name,
                    "arguments": args,
                    "message": f"Action '{name}' is marked as sensitive and requires explicit human approval.",
                },
                "error": f"Human approval required to execute '{name}'.",
                "requires_approval": True,
            }

        # 5. Invocation with Parameter Injection
        try:
            # Check if underlying function accepts 'approved'
            sig = inspect.signature(tool.func)
            call_kwargs = dict(args)
            if "approved" in sig.parameters:
                call_kwargs["approved"] = approved

            result = tool.func(**call_kwargs)

            # Ensure result conforms to standard format
            if isinstance(result, dict) and "success" in result and "status" in result:
                return result

            return {
                "success": True,
                "status": "completed",
                "data": result,
                "error": None,
                "requires_approval": False,
            }

        except TypeError as type_err:
            logger.warning(f"Argument mismatch calling tool '{name}': {type_err}")
            return {
                "success": False,
                "status": "invalid_arguments",
                "data": None,
                "error": f"Invalid arguments for tool '{name}': {type_err}",
                "requires_approval": False,
            }
        except Exception as exc:
            logger.error(f"Unexpected error executing tool '{name}': {exc}")
            return {
                "success": False,
                "status": "error",
                "data": None,
                "error": f"Tool '{name}' execution failed: {exc}",
                "requires_approval": False,
            }


# ============================================================================
# Global Registry Initialization & Tool Registrations
# ============================================================================

registry = ToolRegistry()

# 1. Tavily Web Search Tool
registry.register(
    ToolMetadata(
        name="web_search",
        description="Search the live web for facts, information, and recent events using Tavily Search.",
        category="search",
        requires_approval=False,
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query or natural language question to look up.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of search results to return (default 5).",
                    "default": 5,
                },
            },
            "required": ["query"],
        },
        func=search_web,
    )
)

# 2. Database: Create Task
registry.register(
    ToolMetadata(
        name="db_create_task",
        description="Create a new task in the local SQLite task database.",
        category="database",
        requires_approval=False,
        parameters={
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Title of the task."},
                "description": {"type": "string", "description": "Detailed description or instructions."},
                "priority": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "urgent"],
                    "description": "Task priority level (default: medium).",
                },
                "due_date": {"type": "string", "description": "Due date in YYYY-MM-DD format."},
            },
            "required": ["title"],
        },
        func=tool_create_task,
    )
)

# 3. Database: List Tasks
registry.register(
    ToolMetadata(
        name="db_list_tasks",
        description="List tasks from the local SQLite database with optional filters for status or priority.",
        category="database",
        requires_approval=False,
        parameters={
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["pending", "in_progress", "completed", "cancelled"],
                    "description": "Filter by task status.",
                },
                "priority": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "urgent"],
                    "description": "Filter by task priority.",
                },
            },
            "required": [],
        },
        func=tool_list_tasks,
    )
)

# 4. Database: Get Task
registry.register(
    ToolMetadata(
        name="db_get_task",
        description="Retrieve a single task record by its numeric ID.",
        category="database",
        requires_approval=False,
        parameters={
            "type": "object",
            "properties": {
                "task_id": {"type": "integer", "description": "Primary key ID of the task."},
            },
            "required": ["task_id"],
        },
        func=tool_get_task,
    )
)

# 5. Database: Update Task
registry.register(
    ToolMetadata(
        name="db_update_task",
        description="Update properties of an existing task (title, description, priority, status, due_date).",
        category="database",
        requires_approval=False,
        parameters={
            "type": "object",
            "properties": {
                "task_id": {"type": "integer", "description": "Primary key ID of the task to update."},
                "title": {"type": "string", "description": "Updated title."},
                "description": {"type": "string", "description": "Updated description."},
                "priority": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "urgent"],
                    "description": "Updated priority.",
                },
                "status": {
                    "type": "string",
                    "enum": ["pending", "in_progress", "completed", "cancelled"],
                    "description": "Updated status.",
                },
                "due_date": {"type": "string", "description": "Updated due date in YYYY-MM-DD format."},
            },
            "required": ["task_id"],
        },
        func=tool_update_task,
    )
)

# 6. Database: Complete Task
registry.register(
    ToolMetadata(
        name="db_complete_task",
        description="Mark a task as completed by setting its status to 'completed'.",
        category="database",
        requires_approval=False,
        parameters={
            "type": "object",
            "properties": {
                "task_id": {"type": "integer", "description": "ID of the task to complete."},
            },
            "required": ["task_id"],
        },
        func=tool_complete_task,
    )
)

# 7. Database: Delete Task (SENSITIVE - REQUIRES APPROVAL)
registry.register(
    ToolMetadata(
        name="db_delete_task",
        description="Permanently delete a task from the database. Requires explicit human approval.",
        category="database",
        requires_approval=True,
        parameters={
            "type": "object",
            "properties": {
                "task_id": {"type": "integer", "description": "ID of the task to permanently delete."},
            },
            "required": ["task_id"],
        },
        func=tool_delete_task,
    )
)

# 8. Schedule Planner: Generate Schedule
registry.register(
    ToolMetadata(
        name="generate_schedule",
        description="Generate a deterministic daily time-slot schedule for a list of tasks sorted by priority.",
        category="scheduling",
        requires_approval=False,
        parameters={
            "type": "object",
            "properties": {
                "tasks": {
                    "type": "array",
                    "description": "List of task objects (each with title, priority, optional duration_minutes).",
                },
                "start_time": {
                    "type": "string",
                    "description": "Day start time in 24-hr HH:MM format (default: '09:00').",
                },
                "end_time": {
                    "type": "string",
                    "description": "Day end time in 24-hr HH:MM format (default: '17:00').",
                },
                "date": {
                    "type": "string",
                    "description": "Date string (YYYY-MM-DD).",
                },
                "buffer_minutes": {
                    "type": "integer",
                    "description": "Break duration between tasks in minutes (default: 5).",
                },
            },
            "required": ["tasks"],
        },
        func=generate_schedule,
    )
)
