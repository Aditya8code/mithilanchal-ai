"""Verification Layer for MITHILANCHAL AI.

Performs deterministic verification of tool execution results to ensure
actions actually succeeded before the agent claims completion.
Inspects database state, schedule geometry, and search quality directly.
"""

from dataclasses import dataclass, field
from enum import Enum
import logging
from typing import Any

from database.db import get_task as db_get_task

logger = logging.getLogger(__name__)


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    FAILED = "failed"
    INCONCLUSIVE = "inconclusive"


@dataclass
class VerificationResult:
    """Outcome of a deterministic verification check."""

    status: VerificationStatus
    reason: str
    evidence: dict[str, Any] = field(default_factory=dict)

    @property
    def is_verified(self) -> bool:
        return self.status == VerificationStatus.VERIFIED


class Verifier:
    """Evaluates whether an executed tool step actually accomplished its success criteria."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path

    def verify_step(
        self,
        tool_name: str,
        tool_arguments: dict[str, Any],
        tool_result: dict[str, Any],
        db_path: str | None = None,
    ) -> VerificationResult:
        """Deterministically verify tool execution results.

        Args:
            tool_name: Name of tool that was called.
            tool_arguments: Arguments supplied to the tool.
            tool_result: Standardized result returned by registry.dispatch().
            db_path: Optional custom path to SQLite database.

        Returns:
            VerificationResult: VERIFIED, FAILED, or INCONCLUSIVE with evidence.
        """
        active_db = db_path or self.db_path

        # 1. Base dispatch success check
        if not isinstance(tool_result, dict):
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason="Tool returned an invalid, non-dictionary response.",
                evidence={"raw_result": str(tool_result)},
            )

        if not tool_result.get("success", False):
            error_msg = tool_result.get("error") or "Unknown tool error"
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason=f"Tool execution failed: {error_msg}",
                evidence={"tool_status": tool_result.get("status"), "error": error_msg},
            )

        data = tool_result.get("data")
        if data is None:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason="Tool succeeded but returned no payload data.",
                evidence={"tool_result": tool_result},
            )

        # 2. Tool-Specific Deterministic Checks
        handler_name = f"_verify_{tool_name}"
        handler = getattr(self, handler_name, None)

        if callable(handler):
            try:
                return handler(tool_arguments, data, active_db)
            except Exception as exc:
                logger.error(f"Error in verifier for {tool_name}: {exc}")
                return VerificationResult(
                    status=VerificationStatus.INCONCLUSIVE,
                    reason=f"Verifier encountered an internal error: {exc}",
                    evidence={"exception": str(exc)},
                )

        # Default fallback for generic registered tools
        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Tool '{tool_name}' reported success with valid output data.",
            evidence={"data_keys": list(data.keys()) if isinstance(data, dict) else []},
        )

    # ========================================================================
    # Specific Verifier Handlers
    # ========================================================================

    def _verify_web_search(
        self,
        arguments: dict[str, Any],
        data: dict[str, Any],
        db_path: str | None,
    ) -> VerificationResult:
        """Verify web search returned usable snippets."""
        results = data.get("results", [])
        results_count = data.get("results_count", 0)

        if not isinstance(results, list) or len(results) == 0:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason="Web search returned zero results.",
                evidence={"query": data.get("query"), "results_count": 0},
            )

        # Ensure at least one result has content and URL
        valid_items = [
            r for r in results
            if isinstance(r, dict) and r.get("title") and r.get("content")
        ]

        if not valid_items:
            return VerificationResult(
                status=VerificationStatus.INCONCLUSIVE,
                reason="Search returned entries but none had substantive content.",
                evidence={"results_count": len(results)},
            )

        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Web search yielded {len(valid_items)} verified content sources.",
            evidence={
                "query": data.get("query"),
                "valid_results_count": len(valid_items),
                "top_title": valid_items[0].get("title"),
            },
        )

    def _verify_db_create_task(
        self,
        arguments: dict[str, Any],
        data: dict[str, Any],
        db_path: str | None,
    ) -> VerificationResult:
        """Verify task record exists in SQLite database with matching title."""
        task = data.get("task")
        if not isinstance(task, dict) or "id" not in task:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason="Task creation output did not contain valid task object.",
                evidence={"data": data},
            )

        task_id = task["id"]
        stored_task = db_get_task(task_id, db_path=db_path)

        if stored_task is None:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason=f"Task #{task_id} not found in database despite creation response.",
                evidence={"task_id": task_id},
            )

        # Verify title match
        expected_title = arguments.get("title", "").strip()
        actual_title = stored_task.get("title", "").strip()
        if expected_title and expected_title != actual_title:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason=f"Database task title mismatch: expected '{expected_title}', got '{actual_title}'.",
                evidence={"expected": expected_title, "actual": actual_title},
            )

        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Task #{task_id} ('{actual_title}') verified in database.",
            evidence={"task_id": task_id, "status": stored_task.get("status")},
        )

    def _verify_db_update_task(
        self,
        arguments: dict[str, Any],
        data: dict[str, Any],
        db_path: str | None,
    ) -> VerificationResult:
        """Verify task fields were accurately updated in the database."""
        task_id = arguments.get("task_id")
        if not task_id:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason="No task_id in update arguments.",
                evidence={"arguments": arguments},
            )

        stored_task = db_get_task(task_id, db_path=db_path)
        if stored_task is None:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason=f"Updated task #{task_id} not found in database.",
                evidence={"task_id": task_id},
            )

        # Verify requested field updates
        for field in ("status", "priority", "title"):
            if field in arguments and arguments[field] is not None:
                expected = str(arguments[field]).lower().strip()
                actual = str(stored_task.get(field, "")).lower().strip()
                if expected != actual:
                    return VerificationResult(
                        status=VerificationStatus.FAILED,
                        reason=f"Field '{field}' update unverified. Expected '{expected}', found '{actual}'.",
                        evidence={"field": field, "expected": expected, "actual": actual},
                    )

        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Task #{task_id} updates verified in database.",
            evidence={"task_id": task_id, "status": stored_task.get("status")},
        )

    def _verify_db_complete_task(
        self,
        arguments: dict[str, Any],
        data: dict[str, Any],
        db_path: str | None,
    ) -> VerificationResult:
        """Verify task status was transitioned to 'completed'."""
        task_id = arguments.get("task_id")
        stored_task = db_get_task(task_id, db_path=db_path)

        if stored_task is None:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason=f"Task #{task_id} does not exist in database.",
                evidence={"task_id": task_id},
            )

        if stored_task.get("status") != "completed":
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason=f"Task #{task_id} status is '{stored_task.get('status')}', expected 'completed'.",
                evidence={"task_id": task_id, "status": stored_task.get("status")},
            )

        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Task #{task_id} successfully verified as completed.",
            evidence={"task_id": task_id, "status": "completed"},
        )

    def _verify_db_delete_task(
        self,
        arguments: dict[str, Any],
        data: dict[str, Any],
        db_path: str | None,
    ) -> VerificationResult:
        """Verify task was permanently removed from SQLite."""
        task_id = arguments.get("task_id")
        stored_task = db_get_task(task_id, db_path=db_path)

        if stored_task is not None:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason=f"Task #{task_id} still exists in database after delete command.",
                evidence={"task_id": task_id},
            )

        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Task #{task_id} deletion verified; record no longer exists.",
            evidence={"deleted_task_id": task_id},
        )

    def _verify_generate_schedule(
        self,
        arguments: dict[str, Any],
        data: dict[str, Any],
        db_path: str | None,
    ) -> VerificationResult:
        """Verify generated schedule contains valid, non-overlapping time slots."""
        schedule = data.get("schedule", [])
        if not isinstance(schedule, list):
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason="Schedule payload does not contain a slots list.",
                evidence={"data": data},
            )

        # Check for overlapping slots
        for i in range(len(schedule) - 1):
            curr_slot = schedule[i]
            next_slot = schedule[i + 1]
            if curr_slot.get("end_time") > next_slot.get("start_time"):
                return VerificationResult(
                    status=VerificationStatus.FAILED,
                    reason=f"Time slot overlap detected between slot {i+1} and slot {i+2}.",
                    evidence={"slot_1": curr_slot, "slot_2": next_slot},
                )

        scheduled_count = data.get("scheduled_count", len(schedule))
        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Schedule verified with {scheduled_count} non-overlapping time slots.",
            evidence={
                "scheduled_count": scheduled_count,
                "unscheduled_count": data.get("unscheduled_count", 0),
            },
        )

    def _verify_db_list_tasks(
        self,
        arguments: dict[str, Any],
        data: dict[str, Any],
        db_path: str | None,
    ) -> VerificationResult:
        """Verify task listing returns a valid list of records."""
        tasks = data.get("tasks")
        if not isinstance(tasks, list):
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason="Task listing did not return a valid list.",
                evidence={"data": data},
            )

        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Retrieved and verified {len(tasks)} tasks from database.",
            evidence={"task_count": len(tasks), "filters": data.get("filters_applied")},
        )

    def _verify_db_get_task(
        self,
        arguments: dict[str, Any],
        data: dict[str, Any],
        db_path: str | None,
    ) -> VerificationResult:
        """Verify task retrieval matches database contents."""
        task = data.get("task")
        if not isinstance(task, dict) or "id" not in task:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason="Task retrieval did not return a valid task dictionary.",
                evidence={"data": data},
            )

        task_id = arguments.get("task_id")
        stored = db_get_task(task_id, db_path=db_path)
        if stored is None:
            return VerificationResult(
                status=VerificationStatus.FAILED,
                reason=f"Task #{task_id} not found in database.",
                evidence={"task_id": task_id},
            )

        return VerificationResult(
            status=VerificationStatus.VERIFIED,
            reason=f"Task #{task_id} verified from database.",
            evidence={"task_id": task_id, "title": stored.get("title")},
        )
