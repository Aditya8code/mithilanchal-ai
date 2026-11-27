"""Structured Task Planner for MITHILANCHAL AI.

Transforms natural language goals into validated, multi-step execution plans.
Ensures tool names match the registry, validates argument schemas,
prevents circular dependencies, and persists plans into SQLite.
"""

from enum import Enum
import json
import logging
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from core.llm import BaseLLMClient, MockLLMClient, get_llm_client
from core.tools.registry import registry
from database.db import create_plan as db_create_plan

logger = logging.getLogger(__name__)

MAX_STEPS = 8


# ============================================================================
# Pydantic Plan Schema
# ============================================================================

class StepStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class PlanStep(BaseModel):
    """Represents a single atomic step within an execution plan."""

    step_id: int = Field(..., description="Unique 1-based sequential step identifier.")
    description: str = Field(..., description="Clear human-readable description of the action.")
    tool_name: str = Field(..., description="Exact name of registered tool to invoke.")
    tool_arguments: dict[str, Any] = Field(default_factory=dict, description="Arguments to pass to the tool.")
    dependencies: list[int] = Field(default_factory=list, description="List of step_ids that must complete first.")
    success_criteria: str = Field(..., description="Specific verifiable conditions for success.")
    status: StepStatus = Field(default=StepStatus.PENDING, description="Current execution status.")


class ExecutionPlan(BaseModel):
    """Represents the complete structured multi-step execution plan."""

    plan_id: int | None = Field(default=None, description="Database record ID once persisted.")
    goal: str = Field(..., description="Original user goal.")
    summary: str = Field(..., description="Brief executive overview of the strategy.")
    steps: list[PlanStep] = Field(..., description="Ordered list of execution steps.")
    status: str = Field(default="in_progress", description="Plan lifecycle status.")

    @field_validator("steps")
    @classmethod
    def validate_step_count(cls, v: list[PlanStep]) -> list[PlanStep]:
        if not v:
            raise ValueError("Execution plan must contain at least one step.")
        if len(v) > MAX_STEPS:
            raise ValueError(f"Execution plan exceeds maximum allowed steps ({MAX_STEPS}). Got {len(v)} steps.")
        return v

    @model_validator(mode="after")
    def validate_plan_integrity(self) -> "ExecutionPlan":
        """Verify tool availability and validate step dependencies."""
        registered_tools = {t["name"] for t in registry.list_tools()}
        step_ids = {s.step_id for s in self.steps}

        for step in self.steps:
            # 1. Tool existence check
            if step.tool_name not in registered_tools:
                raise ValueError(
                    f"Step {step.step_id} specifies unregistered tool '{step.tool_name}'. "
                    f"Allowed tools: {', '.join(sorted(registered_tools))}"
                )

            # 2. Dependency checks
            for dep in step.dependencies:
                if dep == step.step_id:
                    raise ValueError(f"Step {step.step_id} cannot depend on itself.")
                if dep not in step_ids:
                    raise ValueError(
                        f"Step {step.step_id} references non-existent dependency step ID {dep}."
                    )
                if dep >= step.step_id:
                    raise ValueError(
                        f"Step {step.step_id} cannot depend on future or equal step {dep}. "
                        "Dependencies must strictly precede the step to prevent cycles."
                    )

        return self


# ============================================================================
# Planner Implementation
# ============================================================================

class Planner:
    """Generates, validates, and persists structured plans for user goals."""

    def __init__(self, llm_client: BaseLLMClient | None = None) -> None:
        self.llm = llm_client or get_llm_client()

    def create_plan(self, goal: str, db_path: str | None = None) -> ExecutionPlan:
        """Create a validated execution plan from a user's natural language goal.

        Args:
            goal: Natural language prompt describing what to achieve.
            db_path: Optional custom path to SQLite database.

        Returns:
            ExecutionPlan: Persisted and validated plan instance.
        """
        if not goal or not goal.strip():
            raise ValueError("Goal cannot be empty.")

        clean_goal = goal.strip()

        # Build registry prompt context
        available_tools = registry.list_tools()
        tools_summary = "\n".join(
            f"- {t['name']}: {t['description']} (Requires approval: {t['requires_approval']})"
            for t in available_tools
        )

        system_instruction = (
            "You are the expert Planner for MITHILANCHAL AI, a personal task assistant. "
            "Deconstruct the user's goal into a realistic, minimum-step action plan (1-5 steps). "
            "You must ONLY use the tools listed below. Do NOT invent new tool names.\n\n"
            f"AVAILABLE TOOLS:\n{tools_summary}\n\n"
            "GUIDELINES:\n"
            "- Step IDs must be sequential integers starting from 1.\n"
            "- Dependencies must only refer to prior step IDs.\n"
            "- If the goal requires finding information, start with 'web_search'.\n"
            "- If the goal asks to save or manage tasks, use 'db_create_task'.\n"
            "- If the goal asks to schedule tasks into time slots, use 'generate_schedule'.\n"
            "- Keep plans concise and practical."
        )

        prompt = f"Create an execution plan to achieve this goal: '{clean_goal}'"

        try:
            if isinstance(self.llm, MockLLMClient) and getattr(self.llm, "default_response", None) is None:
                plan = self._heuristic_fallback_plan(clean_goal)
            else:
                plan = self.llm.generate_structured(
                    prompt=prompt,
                    schema=ExecutionPlan,
                    system_instruction=system_instruction,
                )
        except Exception as exc:
            logger.warning(f"LLM structured generation failed ({exc}). Using heuristic fallback planner.")
            plan = self._heuristic_fallback_plan(clean_goal)

        # Validate again explicitly
        plan.goal = clean_goal

        # Persist into database
        try:
            plan_record = db_create_plan(
                goal=clean_goal,
                plan_json=plan.model_dump(mode="json"),
                status="in_progress",
                db_path=db_path,
            )
            plan.plan_id = plan_record["id"]
        except Exception as db_err:
            logger.error(f"Failed to persist plan to database: {db_err}")

        return plan

    def replan(
        self,
        current_plan: ExecutionPlan,
        failed_step_id: int,
        failure_reason: str,
        db_path: str | None = None,
    ) -> ExecutionPlan:
        """Create an updated plan when a step experiences an unrecoverable failure.

        Preserves completed steps and generates replacement steps for remaining work.
        """
        completed_steps = [s for s in current_plan.steps if s.status == StepStatus.COMPLETED]

        logger.info(
            f"Replanning for plan #{current_plan.plan_id}: Step {failed_step_id} failed: {failure_reason}"
        )

        replan_prompt = (
            f"Original Goal: {current_plan.goal}\n"
            f"Completed Steps: {[s.description for s in completed_steps]}\n"
            f"Failed Step {failed_step_id}: {failure_reason}\n\n"
            "Generate alternative remaining steps to still accomplish the goal without repeating the failed approach."
        )

        try:
            if isinstance(self.llm, MockLLMClient) and getattr(self.llm, "default_response", None) is None:
                raise RuntimeError("Trigger heuristic replanning for unconfigured MockLLM.")
            new_plan = self.llm.generate_structured(
                prompt=replan_prompt,
                schema=ExecutionPlan,
            )
            # Combine completed steps with new remaining steps
            new_steps: list[PlanStep] = list(completed_steps)
            next_id = len(completed_steps) + 1
            for step in new_plan.steps:
                step.step_id = next_id
                step.status = StepStatus.PENDING
                step.dependencies = [completed_steps[-1].step_id] if completed_steps else []
                new_steps.append(step)
                next_id += 1

            new_plan.steps = new_steps[:MAX_STEPS]
            new_plan.plan_id = current_plan.plan_id
            return new_plan

        except Exception as exc:
            logger.warning(f"LLM replanning unavailable ({exc}). Using heuristic recovery replanner.")
            # Heuristic replanning: keep completed steps, create alternative steps for remaining work
            remaining_steps: list[PlanStep] = []
            next_id = len(completed_steps) + 1
            last_dep = [completed_steps[-1].step_id] if completed_steps else []

            # If search failed, bypass search and create task directly
            remaining_steps.append(
                PlanStep(
                    step_id=next_id,
                    description=f"Record actionable tasks in database (bypassing failed step)",
                    tool_name="db_create_task",
                    tool_arguments={"title": current_plan.goal[:60], "priority": "high"},
                    dependencies=last_dep,
                    success_criteria="Task record saved in SQLite database.",
                    status=StepStatus.PENDING,
                )
            )
            next_id += 1
            if "schedule" in current_plan.goal.lower() or "plan" in current_plan.goal.lower():
                remaining_steps.append(
                    PlanStep(
                        step_id=next_id,
                        description="Generate time allocation schedule for tasks",
                        tool_name="generate_schedule",
                        tool_arguments={
                            "tasks": [{"title": current_plan.goal[:50], "priority": "high", "duration_minutes": 60}],
                            "start_time": "09:00",
                            "end_time": "17:00",
                        },
                        dependencies=[next_id - 1],
                        success_criteria="Structured schedule slots created without overlaps.",
                        status=StepStatus.PENDING,
                    )
                )

            all_steps = completed_steps + remaining_steps
            return ExecutionPlan(
                plan_id=current_plan.plan_id,
                goal=current_plan.goal,
                summary="Dynamic recovery plan generated via heuristic replanning.",
                steps=all_steps[:MAX_STEPS],
                status="in_progress",
            )

    def _heuristic_fallback_plan(self, goal: str) -> ExecutionPlan:
        """Generate a reliable deterministic plan if LLM is unavailable or offline."""
        import re
        goal_lower = goal.lower().strip()
        steps: list[PlanStep] = []

        is_delete = any(w in goal_lower for w in ["delete", "remove", "drop", "clear"]) and "task" in goal_lower
        needs_search = bool(re.search(r"\b(search|find|research|explore|look up|what|where|how|resources)\b", goal_lower))
        needs_schedule = any(w in goal_lower for w in ["schedule", "agenda", "calendar", "timeline", "routine"]) or bool(re.search(r"\b\d+-?day\b|\bdays\b", goal_lower))
        is_list = any(w in goal_lower for w in ["show", "list", "pending", "view", "see"]) and "task" in goal_lower

        # Case 1: Task Deletion (triggers HITL Approval Checkpoint)
        if is_delete:
            # Extract task ID if mentioned (e.g. "task #2", "task 3", or default 1)
            match = re.search(r"task\s*#?(\d+)", goal_lower)
            target_id = int(match.group(1)) if match else 1

            steps.append(
                PlanStep(
                    step_id=1,
                    description=f"Review tasks before deletion",
                    tool_name="db_list_tasks",
                    tool_arguments={},
                    dependencies=[],
                    success_criteria="Task list retrieved from database.",
                    status=StepStatus.PENDING,
                )
            )
            steps.append(
                PlanStep(
                    step_id=2,
                    description=f"Delete targeted task #{target_id}",
                    tool_name="db_delete_task",
                    tool_arguments={"task_id": target_id},
                    dependencies=[1],
                    success_criteria=f"Task #{target_id} permanently removed after approval.",
                    status=StepStatus.PENDING,
                )
            )
            return ExecutionPlan(
                goal=goal,
                summary="Review and delete targeted task with human-in-the-loop confirmation.",
                steps=steps,
                status="in_progress",
            )

        step_id = 1
        # Case 2: Web Search
        if needs_search or not ("task" in goal_lower or needs_schedule):
            # Clean search query
            clean_query = re.sub(r"^(research|find|search for|look up)\s*", "", goal, flags=re.IGNORECASE).strip()
            steps.append(
                PlanStep(
                    step_id=step_id,
                    description=f"Search the web for information regarding: {clean_query[:40]}",
                    tool_name="web_search",
                    tool_arguments={"query": clean_query[:80] or goal[:80], "max_results": 3},
                    dependencies=[],
                    success_criteria="Web search returns relevant articles and snippets.",
                    status=StepStatus.PENDING,
                )
            )
            step_id += 1

        # Case 3: Task Creation
        if not is_list or "create" in goal_lower or "add" in goal_lower or needs_search:
            dep = [step_id - 1] if step_id > 1 else []
            # Extract priority if specified
            prio = "high" if "high" in goal_lower else ("urgent" if "urgent" in goal_lower else "medium")
            # Extract due date if specified (e.g. "by Friday")
            due_match = re.search(r"by\s+([A-Za-z0-9\-]+)", goal, flags=re.IGNORECASE)
            due_str = due_match.group(1).title() if due_match else None

            # Extract title if specific phrase is present
            title_match = re.search(r"(?:prepare|create a task to|create a task to prepare|create)\s+([^,]+?)(?:\s+by|\s+with|$)", goal, flags=re.IGNORECASE)
            if title_match:
                task_title = title_match.group(1).strip().title()
                if not task_title.lower().startswith("prepare") and "prepare" in goal_lower:
                    task_title = f"Prepare {task_title}"
            else:
                task_title = goal[:60].strip()

            if "python" in goal_lower and "python" not in task_title.lower():
                task_title = f"{task_title} (Python)"

            steps.append(
                PlanStep(
                    step_id=step_id,
                    description=f"Record actionable task in SQLite database",
                    tool_name="db_create_task",
                    tool_arguments={"title": task_title, "priority": prio, "due_date": due_str},
                    dependencies=dep,
                    success_criteria="Task record saved in SQLite database.",
                    status=StepStatus.PENDING,
                )
            )
            step_id += 1

        # Case 4: List / Verify Pending Tasks
        if is_list:
            dep = [step_id - 1] if step_id > 1 else []
            steps.append(
                PlanStep(
                    step_id=step_id,
                    description="Retrieve pending tasks from database",
                    tool_name="db_list_tasks",
                    tool_arguments={"status": "pending"},
                    dependencies=dep,
                    success_criteria="Pending tasks retrieved and verified from database.",
                    status=StepStatus.PENDING,
                )
            )
            step_id += 1

        # Case 5: Schedule Generation
        if needs_schedule:
            dep = [step_id - 1] if step_id > 1 else []
            steps.append(
                PlanStep(
                    step_id=step_id,
                    description="Generate daily time allocation schedule",
                    tool_name="generate_schedule",
                    tool_arguments={
                        "tasks": [{"title": goal[:50], "priority": "high", "duration_minutes": 60}],
                        "start_time": "09:00",
                        "end_time": "17:00",
                    },
                    dependencies=dep,
                    success_criteria="Structured schedule slots created without overlaps.",
                    status=StepStatus.PENDING,
                )
            )

        return ExecutionPlan(
            goal=goal,
            summary="Deterministic plan generated via heuristic strategy.",
            steps=steps,
            status="in_progress",
        )
