"""Unit tests for the Deterministic Verifier."""

from pathlib import Path
import pytest

from core.tools.registry import registry
from core.verifier import VerificationStatus, Verifier
from database.db import create_task, initialize_database


@pytest.fixture
def temp_db(tmp_path: Path) -> str:
    db_file = tmp_path / "test_verifier.db"
    db_path = str(db_file)
    initialize_database(db_path=db_path)
    return db_path


def test_verify_db_create_task_success(temp_db: str):
    """Verify verifier confirms task exists in database with matching title."""
    verifier = Verifier(db_path=temp_db)
    dispatch_res = registry.dispatch(
        name="db_create_task",
        arguments={"title": "Visit Mithila Museum", "priority": "high", "db_path": temp_db},
    )

    verif_res = verifier.verify_step(
        tool_name="db_create_task",
        tool_arguments={"title": "Visit Mithila Museum"},
        tool_result=dispatch_res,
        db_path=temp_db,
    )

    assert verif_res.status == VerificationStatus.VERIFIED
    assert verif_res.is_verified is True
    assert "Visit Mithila Museum" in verif_res.reason


def test_verify_db_create_task_title_mismatch(temp_db: str):
    """Verify verifier detects if database title does not match requested title."""
    verifier = Verifier(db_path=temp_db)
    dispatch_res = registry.dispatch(
        name="db_create_task",
        arguments={"title": "Actual Title", "db_path": temp_db},
    )

    # Supply an expected title that does not match
    verif_res = verifier.verify_step(
        tool_name="db_create_task",
        tool_arguments={"title": "Expected Title"},
        tool_result=dispatch_res,
        db_path=temp_db,
    )

    assert verif_res.status == VerificationStatus.FAILED
    assert "mismatch" in verif_res.reason


def test_verify_db_complete_task_success(temp_db: str):
    """Verify verifier confirms task status is completed."""
    task = create_task(title="Study Madhubani Styles", db_path=temp_db)
    dispatch_res = registry.dispatch(
        name="db_complete_task",
        arguments={"task_id": task["id"], "db_path": temp_db},
    )

    verifier = Verifier(db_path=temp_db)
    verif_res = verifier.verify_step(
        tool_name="db_complete_task",
        tool_arguments={"task_id": task["id"]},
        tool_result=dispatch_res,
        db_path=temp_db,
    )

    assert verif_res.status == VerificationStatus.VERIFIED
    assert "completed" in verif_res.reason


def test_verify_db_delete_task_success(temp_db: str):
    """Verify verifier confirms task no longer exists after approved deletion."""
    task = create_task(title="Temporary Task", db_path=temp_db)
    dispatch_res = registry.dispatch(
        name="db_delete_task",
        arguments={"task_id": task["id"], "db_path": temp_db},
        approved=True,
    )

    verifier = Verifier(db_path=temp_db)
    verif_res = verifier.verify_step(
        tool_name="db_delete_task",
        tool_arguments={"task_id": task["id"]},
        tool_result=dispatch_res,
        db_path=temp_db,
    )

    assert verif_res.status == VerificationStatus.VERIFIED
    assert "deletion verified" in verif_res.reason


def test_verify_generate_schedule_success():
    """Verify verifier checks non-overlapping schedule slots."""
    verifier = Verifier()
    dispatch_res = registry.dispatch(
        name="generate_schedule",
        arguments={
            "tasks": [
                {"title": "Task 1", "duration_minutes": 30},
                {"title": "Task 2", "duration_minutes": 45},
            ],
            "start_time": "10:00",
            "end_time": "12:00",
        },
    )

    verif_res = verifier.verify_step(
        tool_name="generate_schedule",
        tool_arguments={},
        tool_result=dispatch_res,
    )

    assert verif_res.status == VerificationStatus.VERIFIED
    assert "Schedule verified" in verif_res.reason


def test_verify_web_search_empty_results_fails():
    """Verify verifier marks search as failed if results list is empty."""
    verifier = Verifier()
    fake_result = {
        "success": True,
        "status": "completed",
        "data": {"query": "empty query", "results_count": 0, "results": []},
        "error": None,
    }

    verif_res = verifier.verify_step(
        tool_name="web_search",
        tool_arguments={"query": "test"},
        tool_result=fake_result,
    )

    assert verif_res.status == VerificationStatus.FAILED
    assert "zero results" in verif_res.reason


def test_verify_db_list_tasks_success(temp_db: str):
    """Verify verifier confirms task list returned from database."""
    create_task(title="Task Alpha", db_path=temp_db)
    dispatch_res = registry.dispatch(name="db_list_tasks", arguments={"db_path": temp_db})

    verifier = Verifier(db_path=temp_db)
    verif_res = verifier.verify_step(
        tool_name="db_list_tasks",
        tool_arguments={},
        tool_result=dispatch_res,
        db_path=temp_db,
    )
    assert verif_res.status == VerificationStatus.VERIFIED
    assert "Retrieved and verified" in verif_res.reason


def test_verify_db_get_task_success(temp_db: str):
    """Verify verifier confirms individual task fetched from database."""
    task = create_task(title="Task Beta", db_path=temp_db)
    dispatch_res = registry.dispatch(name="db_get_task", arguments={"task_id": task["id"], "db_path": temp_db})

    verifier = Verifier(db_path=temp_db)
    verif_res = verifier.verify_step(
        tool_name="db_get_task",
        tool_arguments={"task_id": task["id"]},
        tool_result=dispatch_res,
        db_path=temp_db,
    )
    assert verif_res.status == VerificationStatus.VERIFIED
    assert "verified from database" in verif_res.reason
