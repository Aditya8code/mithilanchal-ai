"""End-to-End Validation Tests for the Three Hackathon Demo Scenarios.

Verifies the exact workflows, tools, database persistence, schedule generation,
verification checks, and Human-in-the-Loop approval/rejection gates.
"""

from pathlib import Path
from unittest.mock import patch
import pytest

from core.engine import AgentState, ExecutionEngine
from core.llm import MockLLMClient
from database.db import create_task, get_all_tasks, get_execution_logs, get_task, initialize_database


@pytest.fixture
def temp_db(tmp_path: Path) -> str:
    """Initialize an isolated temporary database for demo testing."""
    db_file = tmp_path / "test_demo_scenarios.db"
    db_path = str(db_file)
    initialize_database(db_path=db_path)
    return db_path


# ============================================================================
# SCENARIO 1: Autonomous Research & Planning
# ============================================================================

def test_scenario_1_autonomous_research_and_planning(temp_db: str):
    """Scenario 1: Research free Python resources, record task, and schedule 7-day agenda."""
    goal = "Research the best free resources for learning Python programming and create a structured 7-day learning plan for a beginner."

    # Mock live search to return authentic-looking Python learning resources
    mock_search_results = {
        "results": [
            {
                "title": "Official Python Tutorial",
                "url": "https://docs.python.org/3/tutorial/",
                "content": "Comprehensive official Python documentation for beginners covering syntax, loops, and data structures.",
                "score": 0.99,
            },
            {
                "title": "Automate the Boring Stuff with Python",
                "url": "https://automatetheboringstuff.com/",
                "content": "Practical, free programming course for beginners focusing on real-world automation tasks.",
                "score": 0.95,
            },
        ]
    }

    engine = ExecutionEngine(llm_client=MockLLMClient(), db_path=temp_db)

    with patch.dict("os.environ", {"TAVILY_API_KEY": "tvly-mock-demo-key"}), patch("core.tools.search_tool.TavilyClient") as MockClient:
        instance = MockClient.return_value
        instance.search.return_value = mock_search_results

        result = engine.start(goal=goal, db_path=temp_db)

        # 1. Engine should finish with COMPLETED
        assert result["state"] == AgentState.COMPLETED.value
        assert engine.state == AgentState.COMPLETED

        # 2. Database should have created the learning task
        tasks = get_all_tasks(db_path=temp_db)
        assert len(tasks) >= 1
        assert any("Python" in t["title"] for t in tasks)

        # 3. Execution logs should record web_search, db_create_task, and generate_schedule
        logs = get_execution_logs(db_path=temp_db)
        assert len(logs) >= 3
        tools_executed = {log["tool_name"] for log in logs}
        assert "web_search" in tools_executed
        assert "db_create_task" in tools_executed
        assert "generate_schedule" in tools_executed

        # 4. Verification outcomes must all be verified
        for log in logs:
            assert log["status"] == "verified"

        # 5. Executive summary should accurately reflect completion
        summary = engine.get_execution_summary()
        assert summary["final_state"] == "COMPLETED"
        assert summary["completed_steps_count"] >= 3
        assert summary["failed_steps_count"] == 0


# ============================================================================
# SCENARIO 2: Task Management & SQLite Persistence
# ============================================================================

def test_scenario_2_task_management(temp_db: str):
    """Scenario 2: Parse DBMS notes task with high priority and due date, then list pending tasks."""
    goal = "Create a task to prepare my DBMS notes by Friday with high priority, then show me my pending tasks."

    engine = ExecutionEngine(llm_client=MockLLMClient(), db_path=temp_db)
    result = engine.start(goal=goal, db_path=temp_db)

    # 1. Engine completes
    assert result["state"] == AgentState.COMPLETED.value
    assert engine.state == AgentState.COMPLETED

    # 2. Verify task was created in SQLite with requested priority and due date
    tasks = get_all_tasks(status="pending", db_path=temp_db)
    assert len(tasks) == 1
    dbms_task = tasks[0]

    assert "Dbms Notes" in dbms_task["title"] or "DBMS" in dbms_task["title"].upper()
    assert dbms_task["priority"] == "high"
    assert dbms_task["status"] == "pending"
    assert dbms_task["due_date"] == "Friday"

    # 3. Verify logs recorded db_create_task and db_list_tasks
    logs = get_execution_logs(db_path=temp_db)
    tools_used = [l["tool_name"] for l in logs]
    assert "db_create_task" in tools_used
    assert "db_list_tasks" in tools_used

    # 4. Verify all actions were verified against SQLite
    for l in logs:
        assert l["status"] == "verified"


# ============================================================================
# SCENARIO 3: Human-in-the-Loop Safety, Rejection & Approved Deletion
# ============================================================================

def test_scenario_3_human_approval_safety(temp_db: str):
    """Scenario 3: Halt at sensitive task deletion, demonstrate rejection safety, then approve deletion."""
    # Step 0: Create a disposable demo task
    disposable_task = create_task(
        title="Disposable Demo Task #1",
        description="Temporary task created specifically to test safe deletion",
        priority="low",
        status="pending",
        db_path=temp_db,
    )
    task_id = disposable_task["id"]

    goal = "Review my tasks and delete task #1 after asking for my approval."

    engine = ExecutionEngine(llm_client=MockLLMClient(), db_path=temp_db)

    # --- Phase 3A: Start execution -> MUST halt before deleting ---
    state_paused = engine.start(goal=goal, db_path=temp_db)

    assert state_paused["state"] == AgentState.WAITING_FOR_APPROVAL.value
    assert engine.state == AgentState.WAITING_FOR_APPROVAL
    assert state_paused["pending_approval"] is not None
    assert state_paused["pending_approval"]["tool_name"] == "db_delete_task"
    assert state_paused["pending_approval"]["arguments"]["task_id"] == task_id

    # CRITICAL CHECK: Task MUST still exist in database before approval!
    task_before = get_task(task_id, db_path=temp_db)
    assert task_before is not None
    assert task_before["id"] == task_id

    # --- Phase 3B: Test User REJECTION ---
    state_rejected = engine.resume(approved=False, db_path=temp_db)

    # Task MUST STILL exist after rejection!
    task_after_rejection = get_task(task_id, db_path=temp_db)
    assert task_after_rejection is not None
    assert task_after_rejection["title"] == "Disposable Demo Task #1"

    # Audit log must record the rejection
    logs = get_execution_logs(db_path=temp_db)
    assert any(l["status"] == "rejected" for l in logs)

    # --- Phase 3C: Run with explicit APPROVAL ---
    # Re-run the goal and approve the action
    engine2 = ExecutionEngine(llm_client=MockLLMClient(), db_path=temp_db)
    state2_paused = engine2.start(goal=goal, db_path=temp_db)
    assert state2_paused["state"] == AgentState.WAITING_FOR_APPROVAL.value

    # Explicitly approve
    state2_approved = engine2.resume(approved=True, db_path=temp_db)

    assert state2_approved["state"] == AgentState.COMPLETED.value
    assert engine2.state == AgentState.COMPLETED

    # CRITICAL CHECK: Task is now permanently deleted from database
    task_after_approval = get_task(task_id, db_path=temp_db)
    assert task_after_approval is None

    # Verification log must confirm permanent deletion
    logs2 = get_execution_logs(db_path=temp_db)
    del_log = [l for l in logs2 if l["tool_name"] == "db_delete_task" and l["status"] == "verified"]
    assert len(del_log) >= 1
