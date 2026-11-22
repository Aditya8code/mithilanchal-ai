"""Schedule Planner Tool for MITHILANCHAL AI.

A deterministic, rules-based schedule generator that organizes tasks into
non-overlapping time slots based on priority and duration constraints.
Does NOT create external calendar events — produces a proposed agenda.
"""

from datetime import datetime, timezone
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# Numeric rank for priority sorting: lower value = scheduled first
PRIORITY_RANK = {
    "urgent": 1,
    "high": 2,
    "medium": 3,
    "low": 4,
}

TIME_REGEX = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def _parse_time_to_minutes(time_str: str) -> int:
    """Convert an 'HH:MM' 24-hour time string into total minutes since midnight."""
    match = TIME_REGEX.match(time_str.strip())
    if not match:
        raise ValueError(f"Invalid time format '{time_str}'. Expected 24-hour 'HH:MM' (e.g. '09:30').")
    hours, minutes = int(match.group(1)), int(match.group(2))
    return hours * 60 + minutes


def _minutes_to_time_str(minutes: int) -> str:
    """Convert total minutes since midnight into an 'HH:MM' string."""
    hours = (minutes // 60) % 24
    mins = minutes % 60
    return f"{hours:02d}:{mins:02d}"


def generate_schedule(
    tasks: list[dict[str, Any]],
    start_time: str = "09:00",
    end_time: str = "17:00",
    date: str | None = None,
    buffer_minutes: int = 5,
    default_duration_minutes: int = 30,
) -> dict[str, Any]:
    """Generate a structured, non-overlapping daily schedule from a list of tasks.

    Higher priority tasks ('urgent' > 'high' > 'medium' > 'low') are scheduled first.
    Tasks that do not fit into the available time window are returned in 'unscheduled_tasks'.

    Args:
        tasks: List of task dictionaries (each should have 'title', optional 'priority',
               optional 'duration_minutes' or 'duration').
        start_time: Daily start time in 'HH:MM' format (default: '09:00').
        end_time: Daily end time in 'HH:MM' format (default: '17:00').
        date: Target date string (e.g. 'YYYY-MM-DD'). Defaults to today's UTC date.
        buffer_minutes: Break duration in minutes between consecutive tasks (default: 5).
        default_duration_minutes: Duration to assign to tasks that don't specify one (default: 30).

    Returns:
        dict: Standardized result structure containing:
            - scheduled slots with start/end times
            - unscheduled tasks
            - utilization metrics
    """
    # 1. Input Validation
    if not isinstance(tasks, list):
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "tasks must be a list of task objects.",
            "requires_approval": False,
        }

    try:
        start_mins = _parse_time_to_minutes(start_time)
        end_mins = _parse_time_to_minutes(end_time)
    except ValueError as val_err:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": str(val_err),
            "requires_approval": False,
        }

    if start_mins >= end_mins:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": f"start_time ('{start_time}') must be earlier than end_time ('{end_time}').",
            "requires_approval": False,
        }

    if not isinstance(buffer_minutes, int) or buffer_minutes < 0:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "buffer_minutes must be a non-negative integer.",
            "requires_approval": False,
        }

    if not isinstance(default_duration_minutes, int) or default_duration_minutes <= 0:
        return {
            "success": False,
            "status": "invalid_arguments",
            "data": None,
            "error": "default_duration_minutes must be a positive integer.",
            "requires_approval": False,
        }

    target_date = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    available_window = end_mins - start_mins

    if not tasks:
        return {
            "success": True,
            "status": "completed",
            "data": {
                "date": target_date,
                "window_start": start_time,
                "window_end": end_time,
                "available_window_minutes": available_window,
                "total_scheduled_minutes": 0,
                "scheduled_count": 0,
                "unscheduled_count": 0,
                "schedule": [],
                "unscheduled_tasks": [],
                "note": "No tasks provided; schedule is empty.",
            },
            "error": None,
            "requires_approval": False,
        }

    # 2. Priority Sorting (Stable sort maintaining incoming order for same priority)
    def _priority_key(t: dict[str, Any]) -> int:
        p = str(t.get("priority", "medium")).lower().strip()
        return PRIORITY_RANK.get(p, 3)

    sorted_tasks = sorted(tasks, key=_priority_key)

    # 3. Time Allocation Loop
    current_mins = start_mins
    scheduled_slots: list[dict[str, Any]] = []
    unscheduled_tasks: list[dict[str, Any]] = []
    total_task_minutes = 0

    for task in sorted_tasks:
        if not isinstance(task, dict):
            continue

        raw_duration = task.get("duration_minutes") or task.get("duration")
        try:
            duration = int(raw_duration) if raw_duration is not None else default_duration_minutes
            if duration <= 0:
                duration = default_duration_minutes
        except (ValueError, TypeError):
            duration = default_duration_minutes

        if current_mins + duration <= end_mins:
            slot_start = _minutes_to_time_str(current_mins)
            slot_end = _minutes_to_time_str(current_mins + duration)

            scheduled_slots.append({
                "task_id": task.get("id"),
                "task_title": task.get("title", "Untitled Task"),
                "priority": task.get("priority", "medium"),
                "start_time": slot_start,
                "end_time": slot_end,
                "duration_minutes": duration,
            })

            total_task_minutes += duration
            current_mins += duration + buffer_minutes
        else:
            unscheduled_tasks.append({
                "task_id": task.get("id"),
                "task_title": task.get("title", "Untitled Task"),
                "priority": task.get("priority", "medium"),
                "duration_minutes": duration,
                "reason": "Insufficient time remaining in scheduled window.",
            })

    return {
        "success": True,
        "status": "completed",
        "data": {
            "date": target_date,
            "window_start": start_time,
            "window_end": end_time,
            "available_window_minutes": available_window,
            "total_scheduled_minutes": total_task_minutes,
            "scheduled_count": len(scheduled_slots),
            "unscheduled_count": len(unscheduled_tasks),
            "schedule": scheduled_slots,
            "unscheduled_tasks": unscheduled_tasks,
            "note": "This is a proposed schedule only and has not modified any external calendar.",
        },
        "error": None,
        "requires_approval": False,
    }
