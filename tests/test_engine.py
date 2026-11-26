"""Unit tests for the Autonomous Execution Engine.

Verifies the state machine, bounded retries, dynamic replanning,
and Human-in-the-Loop checkpoints.
"""

from pathlib import Path
from unittest.mock import patch
import pytest

from core.engine import AgentState, ExecutionEngine, MAX_RETRIES
from core.llm import MockLLMClient
from core.planner import ExecutionPlan, PlanStep, StepStatus
from database.db import create_task, get_all_tasks, initialize_database


@pytest.fixture
def temp_db(tmp_path: Path) -> str:
    db_file = tmp_path / "test_engine.db"
    db_path = str(db_file)
    initialize_database(db_path=db_path)
    return db_path


# ============================================================================
# 1. Full Autonomous Execution Run
# ============================================================================

def test_engine_autonomous_run_completes(temp_db: str):
    """Verify engine transitions from IDLE -> PLANNING -> EXECUTING -> COMPLETED."""
    mock_plan = {
        "goal": "Organize art gallery visits",
        "summary": "Plan to search and record gallery tasks",
        "steps": [
            {
                "step_id": 1,
                "description": "Create first task",
                "tool_name": "db_create_task",
                "tool_arguments": {"title": "Visit Gallery A", "priority": "high", "db_path": temp_db},
                "dependencies": [],
                "success_criteria": "Task saved in DB.",
                "status": "pending",
            },
            {
                "step_id": 2,
                "description": "Create second task",
                "tool_name": "db_create_task",
                "tool_arguments": {"title": "Visit Gallery B", "priority": "medium", "db_path": temp_db},
                "dependencies": [1],
                "success_criteria": "Task saved in DB.",
                "status": "pending",
            },
        ],
        "status": "in_progress",
    }

    mock_llm = MockLLMClient(default_response=mock_plan)
    engine = ExecutionEngine(llm_client=mock_llm, db_path=temp_db)

    result = engine.start(goal="Organize art gallery visits", db_path=temp_db)

    assert result["state"] == AgentState.COMPLETED.value
    assert engine.state == AgentState.COMPLETED
    assert result["metrics"]["tool_calls_count"] == 2

    # Verify tasks actually exist in SQLite
    tasks = get_all_tasks(db_path=temp_db)
    assert len(tasks) == 2
    titles = {t["title"] for t in tasks}
    assert "Visit Gallery A" in titles
    assert "Visit Gallery B" in titles

    # Verify summary
    summary = engine.get_execution_summary()
    assert summary["final_state"] == "COMPLETED"
    assert summary["completed_steps_count"] == 2


# ============================================================================
# 2. Human-in-the-Loop Checkpoint & Resumption
# ============================================================================

def test_engine_pauses_for_approval_and_resumes_when_approved(temp_db: str):
    """Verify engine pauses at sensitive step and finishes when approved=True."""
    existing_task = create_task(title="Task To Be Deleted", db_path=temp_db)

    mock_plan = {
        "goal": "Delete task safely",
        "summary": "Delete old task",
        "steps": [
            {
                "step_id": 1,
                "description": "Delete outdated task",
                "tool_name": "db_delete_task",
                "tool_arguments": {"task_id": existing_task["id"], "db_path": temp_db},
                "dependencies": [],
                "success_criteria": "Task removed.",
                "status": "pending",
            }
        ],
        "status": "in_progress",
    }

    engine = ExecutionEngine(llm_client=MockLLMClient(default_response=mock_plan), db_path=temp_db)

    # 1. Start execution -> should pause at WAITING_FOR_APPROVAL
    state = engine.start(goal="Delete task safely", db_path=temp_db)

    assert state["state"] == AgentState.WAITING_FOR_APPROVAL.value
    assert engine.state == AgentState.WAITING_FOR_APPROVAL
    assert state["pending_approval"] is not None
    assert state["pending_approval"]["tool_name"] == "db_delete_task"
    assert state["pending_approval"]["step_id"] == 1

    # Task must NOT be deleted yet!
    tasks_before = get_all_tasks(db_path=temp_db)
    assert len(tasks_before) == 1

    # 2. Resume with approval = True -> should complete deletion and mark COMPLETED
    resumed_state = engine.resume(approved=True, db_path=temp_db)

    assert resumed_state["state"] == AgentState.COMPLETED.value
    assert engine.state == AgentState.COMPLETED
    assert resumed_state["pending_approval"] is None

    # Verify task is permanently deleted from database
    tasks_after = get_all_tasks(db_path=temp_db)
    assert len(tasks_after) == 0


def test_engine_handles_approval_rejection_safely(temp_db: str):
    """Verify engine handles human rejection without executing the action."""
    existing_task = create_task(title="Important Milestone", db_path=temp_db)

    mock_plan = {
        "goal": "Delete milestone",
        "summary": "Delete task",
        "steps": [
            {
                "step_id": 1,
                "description": "Delete important milestone",
                "tool_name": "db_delete_task",
                "tool_arguments": {"task_id": existing_task["id"], "db_path": temp_db},
                "dependencies": [],
                "success_criteria": "Task deleted.",
                "status": "pending",
            }
        ],
        "status": "in_progress",
    }

    engine = ExecutionEngine(llm_client=MockLLMClient(default_response=mock_plan), db_path=temp_db)
    engine.start(goal="Delete milestone", db_path=temp_db)
    assert engine.state == AgentState.WAITING_FOR_APPROVAL

    # Reject approval
    resumed_state = engine.resume(approved=False, db_path=temp_db)

    # Task was NOT deleted
    tasks = get_all_tasks(db_path=temp_db)
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Important Milestone"


# ============================================================================
# 3. Bounded Retries & Dynamic Replanning Handling
# ============================================================================

def test_engine_bounded_retries_on_verification_failure(temp_db: str):
    """Verify engine retries up to MAX_RETRIES before failing when replanning is exhausted."""
    mock_plan = {
        "goal": "Trigger retry",
        "summary": "Will fail verification",
        "steps": [
            {
                "step_id": 1,
                "description": "Failing step",
                "tool_name": "db_create_task",
                "tool_arguments": {"title": "Title A", "db_path": temp_db},
                "dependencies": [],
                "success_criteria": "Task verified.",
                "status": "pending",
            }
        ],
        "status": "in_progress",
    }

    engine = ExecutionEngine(
        llm_client=MockLLMClient(default_response=mock_plan),
        db_path=temp_db,
        max_replans=0,  # Isolate step retries without triggering replanning
    )

    # Force verifier to return FAILED
    with patch.object(engine.verifier, "verify_step") as mock_verify:
        from core.verifier import VerificationResult, VerificationStatus
        mock_verify.return_value = VerificationResult(
            status=VerificationStatus.FAILED,
            reason="Simulated persistent verification error",
        )

        state = engine.start(goal="Trigger retry", db_path=temp_db)

        # Should reach exactly MAX_RETRIES (3) attempts on this step and terminate as FAILED
        assert engine.step_retry_counts[1] == MAX_RETRIES
        assert state["state"] == AgentState.FAILED.value


def test_engine_bounded_replanning(temp_db: str):
    """Verify engine replans when step fails, but stops at MAX_REPLANS without infinite loop."""
    mock_plan = {
        "goal": "Trigger replan",
        "summary": "Will trigger replanning",
        "steps": [
            {
                "step_id": 1,
                "description": "Step that forces replanning",
                "tool_name": "db_create_task",
                "tool_arguments": {"title": "Title A", "db_path": temp_db},
                "dependencies": [],
                "success_criteria": "Task verified.",
                "status": "pending",
            }
        ],
        "status": "in_progress",
    }

    engine = ExecutionEngine(llm_client=MockLLMClient(default_response=mock_plan), db_path=temp_db)

    with patch.object(engine.verifier, "verify_step") as mock_verify:
        from core.verifier import VerificationResult, VerificationStatus
        mock_verify.return_value = VerificationResult(
            status=VerificationStatus.FAILED,
            reason="Simulated persistent error requiring replan",
        )

        state = engine.start(goal="Trigger replan", db_path=temp_db)

        # Bounded replans must cap at MAX_REPLANS (2)
        assert engine.replan_count == 2
        assert state["state"] == AgentState.FAILED.value
