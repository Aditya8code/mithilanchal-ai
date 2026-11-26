"""Main Dashboard Controller for MITHILANCHAL AI Streamlit App.

Coordinates session state, user interactions, agent execution lifecycle,
Human-in-the-Loop decision flow, and live database synchronizations.
Organized into a clean, modern 3-tab AI workspace.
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
    """Render the full Streamlit Dashboard interface with tabbed workspace."""
    init_session_state()

    engine: ExecutionEngine = st.session_state.engine
    config_status = st.session_state.config_status

    # 1. Top Header & System Diagnostics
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

    # 3. Clean Workspace Navigation Tabs
    tab_workspace, tab_tasks, tab_logs = st.tabs([
        "⚡ Agent Workspace",
        "📌 SQLite Task Board",
        "📜 Execution Audit Trace",
    ])

    # =========================================================================
    # TAB 1: AGENT WORKSPACE
    # =========================================================================
    with tab_workspace:
        col_main, col_side = st.columns([1.75, 1.25], gap="large")

        with col_main:
            st.markdown("### 🎯 Formulate Goal")

            # Preset Scenario Chips
            st.caption("Quick Scenarios for Hackathon Evaluation:")
            c1, c2, c3 = st.columns(3)
            if c1.button("🔍 Python Learning Plan", use_container_width=True):
                st.session_state.prefill_goal = "Research the best free resources for learning Python programming and create a structured 7-day learning plan for a beginner."
            if c2.button("📝 DBMS Notes & Tasks", use_container_width=True):
                st.session_state.prefill_goal = "Create a task to prepare my DBMS notes by Friday with high priority, then show me my pending tasks."
            if c3.button("🛡️ Safe Task Deletion", use_container_width=True):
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
                    height=85,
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
                        with st.spinner("Agent is formulating plan, querying tools, and verifying outcomes..."):
                            engine.start(user_goal.strip())
                            _sync_engine_to_session(engine)
                        st.rerun()

            # Planning Timeline
            render_plan_timeline(st.session_state.current_plan)

            # Executive Report
            render_executive_report(st.session_state.execution_summary)

        with col_side:
            # Active Agent Metrics Card
            st.markdown("### 📊 Agent Runtime Status")
            m_col1, m_col2 = st.columns(2)
            metrics = engine.get_state().get("metrics", {})
            with m_col1:
                st.markdown(f'<div class="metric-box"><div class="metric-value">{metrics.get("tool_calls_count", 0)}</div><div class="metric-label">Tool Calls</div></div>', unsafe_allow_html=True)
            with m_col2:
                st.markdown(f'<div class="metric-box"><div class="metric-value">{metrics.get("total_retries", 0)}</div><div class="metric-label">Retries Handled</div></div>', unsafe_allow_html=True)

            # Recent Execution Activity Snippet
            st.markdown("### ⚡ Live Activity Stream")
            recent_logs = get_execution_logs()
            if recent_logs:
                for log in reversed(recent_logs[-4:]):
                    t = log.get("tool_name", "tool")
                    s = log.get("status", "unknown").upper()
                    st.markdown(f"- `{t}` &bull; Status: **{s}** &bull; <small style='color: #64748b;'>{log.get('step_description', '')[:35]}...</small>", unsafe_allow_html=True)
            else:
                st.info("No tool activity recorded yet. Run a goal to view live events.")

    # =========================================================================
    # TAB 2: SQLITE TASK BOARD
    # =========================================================================
    with tab_tasks:
        def handle_complete_task(task_id: int):
            tool_complete_task(task_id)
            st.toast(f"Task #{task_id} marked as completed!", icon="✅")
            st.rerun()

        def handle_delete_task(task_id: int):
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
                st.toast(f"Task #{del_id} deleted from SQLite.", icon="🗑️")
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

    # =========================================================================
    # TAB 3: EXECUTION LOGS
    # =========================================================================
    with tab_logs:
        db_logs = get_execution_logs()
        render_execution_logs(logs=db_logs)


def _sync_engine_to_session(engine: ExecutionEngine) -> None:
    """Synchronize engine state snapshot to Streamlit session state."""
    state_snap = engine.get_state()
    st.session_state["agent_state"] = state_snap["state"]
    st.session_state["current_plan"] = state_snap["plan"]
    st.session_state["pending_approval"] = state_snap["pending_approval"]
    st.session_state["execution_summary"] = engine.get_execution_summary()
