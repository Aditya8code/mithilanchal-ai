"""Unit tests for the Schedule Planner Tool.

Verifies deterministic time-slot generation, priority ranking,
boundary checking, and non-overlapping slot allocation.
"""

import pytest

from core.tools.schedule_tool import generate_schedule


# ============================================================================
# 1. Normal Schedule Generation & Priority Ordering
# ============================================================================

def test_generate_schedule_priority_ordering():
    """Verify tasks are scheduled in descending priority order (urgent > high > medium > low)."""
    tasks = [
        {"id": 1, "title": "Read article", "priority": "low", "duration_minutes": 30},
        {"id": 2, "title": "Fix critical server bug", "priority": "urgent", "duration_minutes": 60},
        {"id": 3, "title": "Team sync meeting", "priority": "medium", "duration_minutes": 30},
        {"id": 4, "title": "Submit project proposal", "priority": "high", "duration_minutes": 45},
    ]

    result = generate_schedule(
        tasks=tasks,
        start_time="09:00",
        end_time="17:00",
        buffer_minutes=10,
    )

    assert result["success"] is True
    assert result["status"] == "completed"

    schedule = result["data"]["schedule"]
    assert len(schedule) == 4

    # Priority rank: urgent (id 2) -> high (id 4) -> medium (id 3) -> low (id 1)
    assert schedule[0]["task_id"] == 2
    assert schedule[0]["priority"] == "urgent"
    assert schedule[0]["start_time"] == "09:00"
    assert schedule[0]["end_time"] == "10:00"

    # Next task after 10-min buffer: 10:10
    assert schedule[1]["task_id"] == 4
    assert schedule[1]["priority"] == "high"
    assert schedule[1]["start_time"] == "10:10"
    assert schedule[1]["end_time"] == "10:55"

    assert schedule[2]["task_id"] == 3
    assert schedule[2]["priority"] == "medium"
    assert schedule[2]["start_time"] == "11:05"

    assert schedule[3]["task_id"] == 1
    assert schedule[3]["priority"] == "low"
    assert schedule[3]["start_time"] == "11:45"


# ============================================================================
# 2. Insufficient Time & Unscheduled Tasks
# ============================================================================

def test_generate_schedule_insufficient_time():
    """Verify tasks that don't fit in the window are placed in unscheduled_tasks."""
    tasks = [
        {"id": 1, "title": "Urgent Task A", "priority": "urgent", "duration_minutes": 60},
        {"id": 2, "title": "Urgent Task B", "priority": "urgent", "duration_minutes": 60},
        {"id": 3, "title": "Medium Task C", "priority": "medium", "duration_minutes": 60},
    ]

    # Only a 2-hour window (09:00 to 11:00) with 0 buffer
    result = generate_schedule(
        tasks=tasks,
        start_time="09:00",
        end_time="11:00",
        buffer_minutes=0,
    )

    assert result["success"] is True
    data = result["data"]
    assert data["scheduled_count"] == 2
    assert data["unscheduled_count"] == 1
    assert len(data["unscheduled_tasks"]) == 1
    assert data["unscheduled_tasks"][0]["task_id"] == 3
    assert "Insufficient time" in data["unscheduled_tasks"][0]["reason"]


# ============================================================================
# 3. No Overlapping Time Slots
# ============================================================================

def test_generate_schedule_no_overlapping_slots():
    """Verify that every consecutive slot begins on or after the previous slot's end time."""
    tasks = [
        {"title": f"Task {i}", "duration_minutes": 45, "priority": "medium"}
        for i in range(5)
    ]

    result = generate_schedule(
        tasks=tasks,
        start_time="09:00",
        end_time="18:00",
        buffer_minutes=15,
    )

    schedule = result["data"]["schedule"]
    for i in range(len(schedule) - 1):
        current_end = schedule[i]["end_time"]
        next_start = schedule[i + 1]["start_time"]
        assert next_start >= current_end, f"Slot {i+1} overlaps with slot {i}!"


# ============================================================================
# 4. Input Validation & Edge Cases
# ============================================================================

def test_generate_schedule_invalid_inputs():
    """Verify validation when given malformed times or invalid windows."""
    # start_time >= end_time
    res1 = generate_schedule(tasks=[], start_time="15:00", end_time="09:00")
    assert res1["success"] is False
    assert res1["status"] == "invalid_arguments"
    assert "must be earlier than" in res1["error"]

    # Malformed time format
    res2 = generate_schedule(tasks=[], start_time="9am", end_time="5pm")
    assert res2["success"] is False
    assert res2["status"] == "invalid_arguments"

    # Negative buffer
    res3 = generate_schedule(tasks=[], start_time="09:00", end_time="10:00", buffer_minutes=-5)
    assert res3["success"] is False
    assert res3["status"] == "invalid_arguments"

    # Tasks not a list
    res4 = generate_schedule(tasks="not-a-list")  # type: ignore
    assert res4["success"] is False
    assert res4["status"] == "invalid_arguments"


def test_generate_schedule_empty_tasks():
    """Verify empty task list returns empty schedule safely."""
    result = generate_schedule(tasks=[])
    assert result["success"] is True
    assert result["data"]["scheduled_count"] == 0
    assert result["data"]["schedule"] == []
