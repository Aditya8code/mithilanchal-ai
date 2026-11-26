"""Main Dashboard Controller for MITHILANCHAL AI Streamlit App.

Coordinates session state, user interactions, agent execution lifecycle,
Human-in-the-Loop decision flow, and live database synchronizations.
"""

import logging
from typing import Any
import streamlit as st

from core.config import validate_config
from core.engine import AgentState, ExecutionEngine
from core.tools.db_tool import (
    tool_complete_task,
    tool_create_task,
    tool_delete_task,
)
from database.db import (
    get_all_tasks,
    get_execution_logs,
    initialize_database,
)
from ui.components import (
    render_executive_report,
    render_execution_logs,
    render_header,
    render_hitl_card,
    render_plan_timeline,
    render_task_board,
)

logger = logging.getLogger(__name__)


def init_session_state() -> None:
    """Initialize Streamlit session state keys with safe defaults."""
    # Ensure database tables exist
    try:
        initialize_database()
    except Exception as exc:
        logger.warning(f"Database initialization warning: {exc}")

    if "config_status" not in st.session_state:
        st.session_state.config_status = validate_config(require_ai_keys=False)

    if "engine" not in st.session_state:
        st.session_state.engine = ExecutionEngine()

    if "agent_state" not in st.session_state:
        st.session_state.agent_state = AgentState.IDLE.value

    if "current_plan" not in st.session_state:
        st.session_state.current_plan = None

    if "pending_approval" not in st.session_state:
        st.session_state.pending_approval = None

    if "execution_summary" not in st.session_state:
        st.session_state.execution_summary = None

    if "last_executed_goal" not in st.session_state:
        st.session_state.last_executed_goal = ""

    if "delete_confirmation_id" not in st.session_state:
        st.session_state.delete_confirmation_id = None


def render_dashboard() -> None:
    """Render the full Streamlit Dashboard interface."""
    init_session_state()

    engine: ExecutionEngine = st.session_state.engine
    config_status = st.session_state.config_status

    # 1. Top Header & Diagnostics
    render_header(
        api_status=config_status,
        agent_state=st.session_state.agent_state,
    )

    # 2. Prominent Human-in-the-Loop (HITL) Alert Banner
    if st.session_state.pending_approval:
        def on_approve():
            with st.spinner("Executing approved action..."):
                engine.resume(approved=True)
                _sync_engine_to_session(engine)
            st.rerun()

        def on_reject():
            with st.spinner("Processing rejection and updating plan..."):
                engine.resume(approved=False)
                _sync_engine_to_session(engine)
            st.rerun()

        render_hitl_card(
            pending_approval=st.session_state.pending_approval,
            on_approve=on_approve,
            on_reject=on_reject,
        )

    # 3. Two-Column Layout
    col_main, col_side = st.columns([1.75, 1.25], gap="medium")

    with col_main:
        # A. Goal Input Section
        st.subheader("🎯 Goal / Task Input")

        # Example Goal Chips matching Hackathon Scenarios
        example_cols = st.columns(3)
        if example_cols[0].button("🔍 Python Learning Plan", use_container_width=True):
            st.session_state.prefill_goal = "Research the best free resources for learning Python programming and create a structured 7-day learning plan for a beginner."
        if example_cols[1].button("📝 DBMS Notes & Tasks", use_container_width=True):
            st.session_state.prefill_goal = "Create a task to prepare my DBMS notes by Friday with high priority, then show me my pending tasks."
        if example_cols[2].button("🛡️ Safe Task Deletion", use_container_width=True):
            st.session_state.prefill_goal = "Review my tasks and delete task #1 after asking for my approval."

        default_input = st.session_state.get("prefill_goal", "")
        has_pending = bool(st.session_state.pending_approval)

        if has_pending:
            st.warning("⚠️ **Approval Pending:** Please approve or reject the action above before submitting a new task.")

        with st.form("goal_submission_form"):
            user_goal = st.text_area(
                "Enter your goal in natural language:",
                value=default_input,
                placeholder="e.g. Research local artisan centers in Mithila, record tasks in DB, and schedule visits...",
                height=90,
                disabled=has_pending,
            )
            submit_btn = st.form_submit_button(
                "🚀 Run Personal Task Agent",
                type="primary",
                use_container_width=True,
                disabled=has_pending,
            )

            if submit_btn:
                if not user_goal.strip():
                    st.error("Please enter a non-empty goal.")
                else:
                    st.session_state.prefill_goal = ""
                    with st.spinner("Agent is formulating plan and executing tools..."):
                        engine.start(user_goal.strip())
                        _sync_engine_to_session(engine)
                    st.rerun()

        # B. Planning Timeline
        render_plan_timeline(st.session_state.current_plan)

        # C. Interactive Task Board
        def handle_complete_task(task_id: int):
            tool_complete_task(task_id)
            st.toast(f"Task #{task_id} marked as completed!", icon="✅")
            st.rerun()

        def handle_delete_task(task_id: int):
            # Record delete confirmation target
            st.session_state.delete_confirmation_id = task_id
            st.rerun()

        def handle_create_task(title: str, desc: str, priority: str, due: str | None):
            tool_create_task(title=title, description=desc, priority=priority, due_date=due)
            st.toast("New task created in database!", icon="🎉")
            st.rerun()

        # Task Deletion Confirmation Dialog
        if st.session_state.delete_confirmation_id:
            del_id = st.session_state.delete_confirmation_id
            st.warning(f"⚠️ Are you sure you want to permanently delete task #{del_id}?")
            c1, c2 = st.columns(2)
            if c1.button("Confirm Delete", type="primary", key="confirm_del_btn"):
                tool_delete_task(del_id, approved=True)
                st.session_state.delete_confirmation_id = None
                st.toast(f"Task #{del_id} deleted.", icon="🗑️")
                st.rerun()
            if c2.button("Cancel", key="cancel_del_btn"):
                st.session_state.delete_confirmation_id = None
                st.rerun()

        db_tasks = get_all_tasks()
        render_task_board(
            tasks=db_tasks,
            on_complete=handle_complete_task,
            on_delete=handle_delete_task,
            on_create=handle_create_task,
        )

    with col_side:
        # D. Execution Log Viewer
        db_logs = get_execution_logs()
        render_execution_logs(logs=db_logs)

        # E. Final Executive Report
        render_executive_report(st.session_state.execution_summary)


def _sync_engine_to_session(engine: ExecutionEngine) -> None:
    """Synchronize engine state snapshot to Streamlit session state."""
    state_snap = engine.get_state()
    st.session_state["agent_state"] = state_snap["state"]
    st.session_state["current_plan"] = state_snap["plan"]
    st.session_state["pending_approval"] = state_snap["pending_approval"]
    st.session_state["execution_summary"] = engine.get_execution_summary()
