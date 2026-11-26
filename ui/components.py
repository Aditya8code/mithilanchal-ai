"""UI Components for MITHILANCHAL AI Streamlit Dashboard.

Modular, reusable Streamlit-native UI components for:
- Header and system status
- Plan timeline and progress tracking
- Interactive SQLite task board
- Real-time execution log viewer
- Human-in-the-Loop (HITL) approval cards
- Executive final reports with export functionality
"""

import json
from pathlib import Path
from typing import Any, Callable
import streamlit as st

CSS_FILE = Path(__file__).parent / "styles.css"


def inject_custom_styles() -> None:
    """Inject custom modern CSS styling into the Streamlit app."""
    if CSS_FILE.exists():
        with open(CSS_FILE, "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


def render_header(api_status: dict[str, Any], agent_state: str) -> None:
    """Render the application header, branding, and system status indicators."""
    inject_custom_styles()

    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown('<div class="brand-title">MITHILANCHAL AI</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="brand-subtitle">Your Personal AI Task Agent • Autonomous Planning, Verification & Safety</div>',
            unsafe_allow_html=True,
        )

    with col2:
        # Agent status badge
        state_badge_classes = {
            "IDLE": "badge-idle",
            "PLANNING": "badge-planning",
            "EXECUTING": "badge-executing",
            "VERIFYING": "badge-executing",
            "RETRYING": "badge-executing",
            "WAITING_FOR_APPROVAL": "badge-waiting",
            "COMPLETED": "badge-completed",
            "FAILED": "badge-failed",
        }
        badge_cls = state_badge_classes.get(agent_state, "badge-idle")
        st.markdown(
            f'<div style="text-align: right; padding-top: 0.5rem;">'
            f'<span class="status-badge {badge_cls}">● {agent_state.replace("_", " ")}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    # System Status Bar
    with st.expander("System Configuration & Diagnostics", expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Environment", api_status.get("app_env", "development").title())
        c2.metric("Database", "SQLite Connected" if api_status.get("db_path") else "Disconnected")
        c3.metric("Tavily Search API", "Active" if api_status.get("has_tavily_key") else "Mock / Offline")
        llm_status = "Gemini Active" if api_status.get("has_gemini_key") else (
            "OpenAI Active" if api_status.get("has_openai_key") else "MockLLM (Offline)"
        )
        c4.metric("LLM Provider", llm_status)


def render_plan_timeline(plan: dict[str, Any] | None) -> None:
    """Render the agent's multi-step execution plan with real-time status."""
    st.subheader("📋 Execution Plan Timeline")

    if not plan or not plan.get("steps"):
        st.info("No active plan. Enter a goal above and click **Run Agent** to formulate a strategy.")
        return

    steps = plan.get("steps", [])
    total_steps = len(steps)
    completed_steps = sum(1 for s in steps if s.get("status") == "completed")

    # Progress Bar
    progress_val = completed_steps / total_steps if total_steps > 0 else 0.0
    st.progress(progress_val, text=f"Progress: {completed_steps} of {total_steps} steps completed ({int(progress_val * 100)}%)")

    # Step Cards
    for step in steps:
        step_id = step.get("step_id")
        desc = step.get("description", "No description")
        tool = step.get("tool_name", "unknown")
        status = str(step.get("status", "pending")).lower()
        args = step.get("tool_arguments", {})
        deps = step.get("dependencies", [])
        criteria = step.get("success_criteria", "Execution completes successfully")

        status_icons = {
            "completed": "✅",
            "in_progress": "⏳",
            "failed": "❌",
            "skipped": "⏭️",
            "pending": "⚪",
        }
        icon = status_icons.get(status, "⚪")

        with st.container():
            st.markdown(
                f'<div class="step-card {status}">'
                f'<strong>{icon} Step {step_id}: {desc}</strong><br/>'
                f'<small style="color: #64748b;">Tool: <code>{tool}</code> | Status: <b>{status.upper()}</b>'
                f'{f" | Depends on: {deps}" if deps else ""}</small>'
                f'</div>',
                unsafe_allow_html=True,
            )

            with st.expander(f"Step {step_id} Details & Arguments", expanded=False):
                st.write("**Success Criteria:**", criteria)
                st.code(json.dumps(args, indent=2), language="json")


def render_task_board(
    tasks: list[dict[str, Any]],
    on_complete: Callable[[int], None],
    on_delete: Callable[[int], None],
    on_create: Callable[[str, str, str, str | None], None],
) -> None:
    """Render an interactive Kanban-style task list reading directly from SQLite."""
    st.subheader("📌 SQLite Task Board")

    # Quick Create Form
    with st.expander("➕ Add New Task Manually", expanded=False):
        with st.form("manual_task_form", clear_on_submit=True):
            col1, col2 = st.columns([3, 1])
            with col1:
                new_title = st.text_input("Task Title", placeholder="e.g. Call artisan workshop in Madhubani")
                new_desc = st.text_area("Description (optional)", placeholder="Notes or instructions...")
            with col2:
                new_priority = st.selectbox("Priority", ["medium", "high", "urgent", "low"], index=0)
                new_due = st.date_input("Due Date (optional)", value=None)

            submitted = st.form_submit_button("Create Task")
            if submitted:
                if new_title.strip():
                    on_create(new_title.strip(), new_desc.strip(), new_priority, str(new_due) if new_due else None)
                else:
                    st.warning("Task title cannot be empty.")

    if not tasks:
        st.info("No tasks currently stored in the SQLite database.")
        return

    # Filter tabs
    status_filter = st.radio(
        "Filter by Status:",
        ["All", "Pending", "In Progress", "Completed"],
        horizontal=True,
    )

    filtered_tasks = tasks
    if status_filter != "All":
        target_status = status_filter.lower().replace(" ", "_")
        filtered_tasks = [t for t in tasks if t.get("status") == target_status]

    st.caption(f"Showing {len(filtered_tasks)} of {len(tasks)} tasks")

    # Render Task Items
    priority_colors = {
        "urgent": "🔴",
        "high": "🟠",
        "medium": "🔵",
        "low": "⚪",
    }

    for task in filtered_tasks:
        t_id = task["id"]
        t_title = task["title"]
        t_desc = task.get("description") or "No description provided."
        t_prio = task.get("priority", "medium")
        t_stat = task.get("status", "pending")
        t_due = task.get("due_date") or "None"
        p_icon = priority_colors.get(t_prio, "⚪")

        with st.container():
            c1, c2, c3 = st.columns([4, 1.2, 1.2])
            with c1:
                st.markdown(f"**{p_icon} #{t_id} — {t_title}**")
                st.caption(f"{t_desc} | Due: `{t_due}`")

            with c2:
                if t_stat != "completed":
                    if st.button("Complete", key=f"comp_{t_id}", use_container_width=True):
                        on_complete(t_id)
                else:
                    st.caption("✅ Done")

            with c3:
                # Delete button
                if st.button("Delete", key=f"del_{t_id}", use_container_width=True):
                    on_delete(t_id)

            st.divider()


def render_execution_logs(logs: list[dict[str, Any]]) -> None:
    """Render chronological, expandable execution logs from SQLite."""
    st.subheader("📜 Real-Time Execution Logs")

    if not logs:
        st.info("No tool execution traces recorded yet.")
        return

    st.caption(f"Total Logged Actions: {len(logs)}")

    for log in reversed(logs):  # Show most recent first
        log_id = log.get("id")
        tool = log.get("tool_name", "system")
        status = log.get("status", "unknown")
        step_desc = log.get("step_description") or f"Step ({tool})"
        created_at = log.get("created_at", "")
        attempt = log.get("attempt", 1)

        # Parse JSON fields safely
        raw_in = log.get("input_json")
        raw_out = log.get("output_json")
        try:
            inputs = json.loads(raw_in) if isinstance(raw_in, str) else raw_in
        except Exception:
            inputs = raw_in

        try:
            outputs = json.loads(raw_out) if isinstance(raw_out, str) else raw_out
        except Exception:
            outputs = raw_out

        badge_color = "🟢" if status in ("success", "verified") else ("🔴" if status in ("error", "failed", "rejected") else "🟡")

        with st.expander(f"{badge_color} #{log_id} [{tool}] {step_desc} — Attempt {attempt}", expanded=False):
            st.caption(f"Timestamp: `{created_at}` | Status: **{status.upper()}**")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Tool Arguments (Input):**")
                st.code(json.dumps(inputs, indent=2) if isinstance(inputs, dict) else str(inputs), language="json")
            with col2:
                st.markdown("**Tool Result (Output):**")
                st.code(json.dumps(outputs, indent=2) if isinstance(outputs, dict) else str(outputs), language="json")


def render_hitl_card(
    pending_approval: dict[str, Any] | None,
    on_approve: Callable[[], None],
    on_reject: Callable[[], None],
) -> None:
    """Render the Human-in-the-Loop approval card when an action requires confirmation."""
    if not pending_approval:
        return

    tool_name = pending_approval.get("tool_name", "Unknown Tool")
    step_id = pending_approval.get("step_id", "?")
    desc = pending_approval.get("description", "No description")
    args = pending_approval.get("arguments", {})
    warning = pending_approval.get("warning", "This operation requires confirmation.")

    st.markdown(
        '<div class="hitl-banner">'
        '<div class="hitl-title">⚠️ Human-in-the-Loop Approval Required</div>'
        f'<p>The agent is requesting permission to execute sensitive action on <b>Step {step_id}</b>.</p>'
        f'<p style="color: #b45309; font-weight: 600;">{warning}</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.container():
        st.write(f"**Target Action:** `{tool_name}` — *{desc}*")
        st.markdown("**Action Payload / Arguments:**")
        st.code(json.dumps(args, indent=2), language="json")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("✅ Approve & Proceed", type="primary", use_container_width=True):
                on_approve()
        with col2:
            if st.button("❌ Reject Action", type="secondary", use_container_width=True):
                on_reject()


def render_executive_report(summary: dict[str, Any] | None) -> None:
    """Render the final executive summary report with export/download functionality."""
    st.subheader("📊 Final Executive Report")

    if not summary:
        st.info("Execute a task to view the final executive report.")
        return

    goal = summary.get("goal", "")
    final_state = summary.get("final_state", "UNKNOWN")
    plan_sum = summary.get("plan_summary") or "N/A"
    total_steps = summary.get("total_steps", 0)
    completed = summary.get("completed_steps_count", 0)
    failed = summary.get("failed_steps_count", 0)
    metrics = summary.get("metrics", {})

    state_emoji = "🎉 COMPLETED" if final_state == "COMPLETED" else "⚠️ FAILED"

    st.markdown(f"### {state_emoji}")
    st.write(f"**Goal:** {goal}")
    st.write(f"**Plan Strategy:** {plan_sum}")

    # Metrics Row
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Steps", total_steps)
    m2.metric("Completed Steps", completed)
    m3.metric("Tool Invocations", metrics.get("tool_calls", 0))
    m4.metric("Self-Healing Retries", metrics.get("retries", 0))

    # Completed steps list
    if summary.get("completed_steps"):
        st.markdown("**Verified & Completed Steps:**")
        for s in summary["completed_steps"]:
            st.markdown(f"- Step {s['id']}: *{s['desc']}* (`{s['tool']}`)")

    # Failed steps list
    if summary.get("failed_steps"):
        st.markdown("**Failed or Unverified Steps:**")
        for s in summary["failed_steps"]:
            st.markdown(f"- Step {s['id']}: *{s['desc']}* (`{s['tool']}`)")

    # Markdown export
    report_md = (
        f"# MITHILANCHAL AI — Executive Task Report\n\n"
        f"**Goal:** {goal}\n"
        f"**Final Status:** {final_state}\n"
        f"**Plan Summary:** {plan_sum}\n\n"
        f"## Execution Metrics\n"
        f"- Total Steps: {total_steps}\n"
        f"- Completed: {completed}\n"
        f"- Failed: {failed}\n"
        f"- Tool Calls: {metrics.get('tool_calls', 0)}\n"
        f"- Self-Healing Retries: {metrics.get('retries', 0)}\n"
        f"- Dynamic Replans: {metrics.get('replans', 0)}\n\n"
        f"## Completed Steps\n"
        + "\n".join(f"- Step {s['id']}: {s['desc']} ({s['tool']})" for s in summary.get("completed_steps", []))
        + "\n"
    )

    st.download_button(
        label="📥 Download Executive Report (Markdown)",
        data=report_md,
        file_name="mithilanchal_ai_executive_report.md",
        mime="text/markdown",
        use_container_width=True,
    )
