"""Unit tests for the Structured Planner."""

from pathlib import Path
import pytest

from core.llm import MockLLMClient
from core.planner import ExecutionPlan, PlanStep, Planner, StepStatus
from database.db import get_plan, initialize_database


@pytest.fixture
def temp_db(tmp_path: Path) -> str:
    db_file = tmp_path / "test_planner.db"
    db_path = str(db_file)
    initialize_database(db_path=db_path)
    return db_path


def test_planner_creates_and_persists_plan(temp_db: str):
    """Verify planner creates structured plan and persists it in SQLite."""
    planner = Planner(llm_client=MockLLMClient())
    plan = planner.create_plan(
        goal="Plan a 1-day itinerary for Madhubani art galleries",
        db_path=temp_db,
    )

    assert plan is not None
    assert plan.plan_id is not None
    assert len(plan.steps) >= 1
    assert plan.steps[0].tool_name in {"web_search", "db_create_task"}

    # Verify database persistence
    saved_plan = get_plan(plan.plan_id, db_path=temp_db)
    assert saved_plan is not None
    assert "Madhubani" in saved_plan["goal"]


def test_plan_validation_rejects_unregistered_tools():
    """Verify that specifying an unknown tool name raises a validation error."""
    with pytest.raises(ValueError, match="unregistered tool"):
        ExecutionPlan(
            goal="Test unknown tool",
            summary="Invalid plan",
            steps=[
                PlanStep(
                    step_id=1,
                    description="Run dangerous command",
                    tool_name="unregistered_shell_tool",
                    tool_arguments={},
                    dependencies=[],
                    success_criteria="Should fail",
                )
            ],
        )


def test_plan_validation_rejects_circular_or_invalid_dependencies():
    """Verify dependency checks prevent self-dependency and forward dependencies."""
    # Self-dependency
    with pytest.raises(ValueError, match="cannot depend on itself"):
        ExecutionPlan(
            goal="Test self dep",
            summary="Invalid",
            steps=[
                PlanStep(
                    step_id=1,
                    description="Self dep",
                    tool_name="web_search",
                    tool_arguments={"query": "test"},
                    dependencies=[1],
                    success_criteria="Fail",
                )
            ],
        )

    # Future dependency (cycle prevention)
    with pytest.raises(ValueError, match="cannot depend on future"):
        ExecutionPlan(
            goal="Test future dep",
            summary="Invalid",
            steps=[
                PlanStep(
                    step_id=1,
                    description="Step 1",
                    tool_name="web_search",
                    tool_arguments={"query": "test"},
                    dependencies=[2],
                    success_criteria="Fail",
                ),
                PlanStep(
                    step_id=2,
                    description="Step 2",
                    tool_name="db_create_task",
                    tool_arguments={"title": "test"},
                    dependencies=[],
                    success_criteria="Fail",
                ),
            ],
        )


def test_planner_rejects_empty_goal(temp_db: str):
    """Verify planner raises ValueError on empty goal."""
    planner = Planner(llm_client=MockLLMClient())
    with pytest.raises(ValueError, match="Goal cannot be empty"):
        planner.create_plan(goal="   ", db_path=temp_db)
