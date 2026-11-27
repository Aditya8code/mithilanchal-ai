"""Autonomous Execution Engine for MITHILANCHAL AI.

Orchestrates the multi-step agent lifecycle: planning, tool dispatching,
verification, bounded retries, dynamic replanning, and Human-in-the-Loop checkpoints.
"""

from dataclasses import asdict
from enum import Enum
import logging
from typing import Any

from core.llm import BaseLLMClient, get_llm_client
from core.planner import ExecutionPlan, PlanStep, Planner, StepStatus
from core.tools.registry import registry
from core.verifier import VerificationResult, VerificationStatus, Verifier
from database.db import create_execution_log, get_execution_logs

logger = logging.getLogger(__name__)

# Bounded execution limits
MAX_STEPS = 8
MAX_RETRIES = 3
MAX_REPLANS = 2


class AgentState(str, Enum):
    IDLE = "IDLE"
    PLANNING = "PLANNING"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    RETRYING = "RETRYING"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ExecutionEngine:
    """Stateful, bounded autonomous agent orchestrator."""

    def __init__(
        self,
        llm_client: BaseLLMClient | None = None,
        db_path: str | None = None,
        max_retries: int = MAX_RETRIES,
        max_replans: int = MAX_REPLANS,
    ) -> None:
        self.llm = llm_client or get_llm_client()
        self.db_path = db_path
        self.max_retries = max_retries
        self.max_replans = max_replans
        self.planner = Planner(llm_client=self.llm)
        self.verifier = Verifier(db_path=self.db_path)

        # Agent State
        self.state: AgentState = AgentState.IDLE
        self.current_goal: str = ""
        self.current_plan: ExecutionPlan | None = None
        self.pending_approval: dict[str, Any] | None = None

        # Metrics & Audit
        self.tool_calls_count: int = 0
        self.total_retries: int = 0
        self.replan_count: int = 0
        self.step_retry_counts: dict[int, int] = {}
        self.execution_history: list[dict[str, Any]] = []

    def start(self, goal: str, db_path: str | None = None) -> dict[str, Any]:
        """Start autonomous execution for a natural language user goal.

        Args:
            goal: User's intent or task statement.
            db_path: Optional custom path to SQLite database.

        Returns:
            dict: Current engine state and summary.
        """
        active_db = db_path or self.db_path
        if not goal or not goal.strip():
            raise ValueError("Goal cannot be empty.")

        self.current_goal = goal.strip()
        self.tool_calls_count = 0
        self.total_retries = 0
        self.replan_count = 0
        self.step_retry_counts.clear()
        self.execution_history.clear()
        self.pending_approval = None

        # 1. Planning Phase
        self.state = AgentState.PLANNING
        logger.info(f"Engine state: PLANNING for goal: '{self.current_goal}'")

        try:
            self.current_plan = self.planner.create_plan(self.current_goal, db_path=active_db)
        except Exception as exc:
            logger.error(f"Planning failed: {exc}")
            self.state = AgentState.FAILED
            return self.get_state()

        # 2. Execution Phase
        return self._run_execution_loop(db_path=active_db)

    def resume(self, approved: bool, db_path: str | None = None) -> dict[str, Any]:
        """Resume execution following a Human-in-the-Loop approval decision.

        Args:
            approved: True if user approved the sensitive action; False if rejected.
            db_path: Optional custom path to SQLite database.

        Returns:
            dict: Updated engine state.
        """
        active_db = db_path or self.db_path

        if self.state != AgentState.WAITING_FOR_APPROVAL or not self.pending_approval:
            logger.warning("Attempted to resume engine when not waiting for approval.")
            return self.get_state()

        pending = self.pending_approval
        step_id = pending["step_id"]
        step = self._get_step_by_id(step_id)

        if not approved:
            logger.info(f"User REJECTED sensitive action '{pending['tool_name']}' for step {step_id}.")
            if step:
                step.status = StepStatus.FAILED

            self._record_log(
                step_id=step_id,
                tool_name=pending["tool_name"],
                inputs=pending["arguments"],
                outputs={"rejection": "Human user rejected the sensitive action."},
                status="rejected",
                attempt=1,
                db_path=active_db,
            )

            self.pending_approval = None

            # Attempt replan around rejected step or fail safely
            if self.replan_count < MAX_REPLANS and self.current_plan:
                self.replan_count += 1
                logger.info(f"Replanning after user rejection (replan #{self.replan_count}).")
                self.current_plan = self.planner.replan(
                    self.current_plan,
                    step_id,
                    "Action was rejected by the human user.",
                    db_path=active_db,
                )
                return self._run_execution_loop(db_path=active_db)
            else:
                self.state = AgentState.FAILED
                if self.current_plan:
                    self.current_plan.status = "failed"
                return self.get_state()

        # Approval granted: execute the sensitive action
        logger.info(f"User APPROVED sensitive action '{pending['tool_name']}' for step {step_id}. Executing...")
        self.pending_approval = None
        self.state = AgentState.EXECUTING

        # Dispatch with explicit approved=True
        return self._execute_and_verify_step(step_id, approved=True, db_path=active_db)

    def _run_execution_loop(self, db_path: str | None = None) -> dict[str, Any]:
        """Main bounded execution loop traversing planned steps."""
        active_db = db_path or self.db_path

        if not self.current_plan or not self.current_plan.steps:
            self.state = AgentState.FAILED
            return self.get_state()

        for step in self.current_plan.steps:
            if step.status == StepStatus.COMPLETED:
                continue

            # Verify dependencies are satisfied
            if not self._check_dependencies(step):
                logger.warning(f"Step {step.step_id} cannot run because its dependencies are not completed.")
                step.status = StepStatus.FAILED
                self.state = AgentState.FAILED
                return self.get_state()

            # Check if tool requires human approval
            tool_meta = registry.get(step.tool_name)
            if tool_meta and tool_meta.requires_approval:
                self.state = AgentState.WAITING_FOR_APPROVAL
                self.pending_approval = {
                    "step_id": step.step_id,
                    "tool_name": step.tool_name,
                    "description": step.description,
                    "arguments": step.tool_arguments,
                    "warning": "This is a sensitive operation requiring your confirmation.",
                }
                logger.info(f"Engine PAUSED at step {step.step_id}: WAITING_FOR_APPROVAL for '{step.tool_name}'")
                return self.get_state()

            # Execute unapproved/normal step
            self.state = AgentState.EXECUTING
            result = self._execute_and_verify_step(step.step_id, approved=False, db_path=active_db)

            # If execution paused for approval or failed fatally, return current state
            if self.state in (AgentState.WAITING_FOR_APPROVAL, AgentState.FAILED):
                return result

        # All steps completed successfully
        all_done = all(s.status == StepStatus.COMPLETED for s in self.current_plan.steps)
        if all_done:
            self.state = AgentState.COMPLETED
            self.current_plan.status = "completed"
            logger.info("All steps completed and verified successfully! State: COMPLETED")
        else:
            self.state = AgentState.FAILED
            self.current_plan.status = "failed"

        return self.get_state()

    def _execute_and_verify_step(
        self,
        step_id: int,
        approved: bool = False,
        db_path: str | None = None,
    ) -> dict[str, Any]:
        """Execute a single step, verify output, and handle bounded retries / replanning."""
        active_db = db_path or self.db_path
        step = self._get_step_by_id(step_id)
        if not step:
            self.state = AgentState.FAILED
            return self.get_state()

        step.status = StepStatus.IN_PROGRESS
        attempts = self.step_retry_counts.get(step_id, 0) + 1
        self.step_retry_counts[step_id] = attempts
        self.tool_calls_count += 1

        # Prepare arguments, propagating active db_path to database tools
        tool_args = dict(step.tool_arguments)
        if active_db and step.tool_name.startswith("db_") and "db_path" not in tool_args:
            tool_args["db_path"] = active_db

        # Dispatch tool through central registry
        tool_result = registry.dispatch(
            name=step.tool_name,
            arguments=tool_args,
            approved=approved,
        )

        # Verification phase
        self.state = AgentState.VERIFYING
        verification = self.verifier.verify_step(
            tool_name=step.tool_name,
            tool_arguments=tool_args,
            tool_result=tool_result,
            db_path=active_db,
        )

        # Log audit trail into SQLite
        self._record_log(
            step_id=step.step_id,
            tool_name=step.tool_name,
            inputs=tool_args,
            outputs=tool_result,
            status=verification.status.value,
            attempt=attempts,
            db_path=active_db,
        )

        if verification.is_verified:
            step.status = StepStatus.COMPLETED
            logger.info(f"Step {step.step_id} VERIFIED: {verification.reason}")
            # Continue execution loop
            return self._run_execution_loop(db_path=active_db)

        # Step verification failed: attempt bounded retry
        logger.warning(f"Step {step.step_id} verification FAILED (Attempt {attempts}/{self.max_retries}): {verification.reason}")

        if attempts < self.max_retries:
            self.state = AgentState.RETRYING
            self.total_retries += 1
            logger.info(f"Retrying step {step.step_id} (Retry #{attempts})...")
            return self._execute_and_verify_step(step_id, approved=approved, db_path=active_db)

        # Retries exhausted: attempt dynamic replanning
        step.status = StepStatus.FAILED
        if self.replan_count < self.max_replans and self.current_plan:
            self.replan_count += 1
            logger.info(f"Retries exhausted for step {step.step_id}. Triggering dynamic REPLAN (#{self.replan_count})...")
            self.current_plan = self.planner.replan(
                current_plan=self.current_plan,
                failed_step_id=step.step_id,
                failure_reason=verification.reason,
                db_path=active_db,
            )
            # Reset step retry counts for newly replanned steps
            self.step_retry_counts.clear()
            return self._run_execution_loop(db_path=active_db)

        # Replans also exhausted: fail the agent
        logger.error(f"Step {step.step_id} failed permanently. Max retries & replans reached. Engine: FAILED.")
        self.state = AgentState.FAILED
        if self.current_plan:
            self.current_plan.status = "failed"
        return self.get_state()

    def _check_dependencies(self, step: PlanStep) -> bool:
        """Check if all prerequisite dependencies for this step are completed."""
        if not step.dependencies:
            return True
        for dep_id in step.dependencies:
            dep_step = self._get_step_by_id(dep_id)
            if not dep_step or dep_step.status != StepStatus.COMPLETED:
                return False
        return True

    def _get_step_by_id(self, step_id: int) -> PlanStep | None:
        if not self.current_plan:
            return None
        for step in self.current_plan.steps:
            if step.step_id == step_id:
                return step
        return None

    def _record_log(
        self,
        step_id: int,
        tool_name: str,
        inputs: dict[str, Any],
        outputs: dict[str, Any],
        status: str,
        attempt: int,
        db_path: str | None = None,
    ) -> None:
        """Record execution log entry in memory and SQLite database."""
        entry = {
            "step_id": step_id,
            "tool_name": tool_name,
            "inputs": inputs,
            "outputs": outputs,
            "status": status,
            "attempt": attempt,
        }
        self.execution_history.append(entry)

        plan_id = self.current_plan.plan_id if self.current_plan else None
        try:
            create_execution_log(
                plan_id=plan_id,
                task_id=None,
                step_description=f"Step #{step_id} ({tool_name})",
                tool_name=tool_name,
                input_json=inputs,
                output_json=outputs,
                status=status,
                attempt=attempt,
                db_path=db_path,
            )
        except Exception as exc:
            logger.warning(f"Could not write log to database: {exc}")

    def get_state(self) -> dict[str, Any]:
        """Return serializable snapshot of the engine state."""
        return {
            "state": self.state.value,
            "goal": self.current_goal,
            "plan": self.current_plan.model_dump(mode="json") if self.current_plan else None,
            "pending_approval": self.pending_approval,
            "metrics": {
                "tool_calls_count": self.tool_calls_count,
                "total_retries": self.total_retries,
                "replan_count": self.replan_count,
            },
            "history_count": len(self.execution_history),
        }

    def get_execution_summary(self) -> dict[str, Any]:
        """Return a structured executive summary of the execution run."""
        completed_steps = []
        failed_steps = []
        if self.current_plan:
            for s in self.current_plan.steps:
                if s.status == StepStatus.COMPLETED:
                    completed_steps.append({"id": s.step_id, "desc": s.description, "tool": s.tool_name})
                elif s.status == StepStatus.FAILED:
                    failed_steps.append({"id": s.step_id, "desc": s.description, "tool": s.tool_name})

        return {
            "goal": self.current_goal,
            "final_state": self.state.value,
            "plan_summary": self.current_plan.summary if self.current_plan else None,
            "total_steps": len(self.current_plan.steps) if self.current_plan else 0,
            "completed_steps_count": len(completed_steps),
            "completed_steps": completed_steps,
            "failed_steps_count": len(failed_steps),
            "failed_steps": failed_steps,
            "metrics": {
                "tool_calls": self.tool_calls_count,
                "retries": self.total_retries,
                "replans": self.replan_count,
            },
        }
