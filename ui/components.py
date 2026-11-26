"""UI Components for MITHILANCHAL AI Streamlit Dashboard.

Modular, reusable Streamlit-native UI components adhering to a modern,
minimalist AI productivity workspace design.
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

    col1, col2 = st.columns([3, 1.2])
    with col1:
        st.markdown(
            '<div class="brand-container">'
            '<h1 class="brand-title">MITHILANCHAL AI</h1>'
            '<div class="brand-subtitle">Your Personal AI Task Agent &bull; Autonomous Planning, Execution & Safety</div>'
            '</div>',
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
            f'<div style="text-align: right; padding-top: 0.75rem;">'
            f'<span class="status-badge {badge_cls}">'
            f'● {agent_state.replace("_", " ")}'
            f'</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    # Collapsible System Diagnostics & Provider Check
    with st.expander("System Configuration & Health Diagnostics", expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Environment", str(api_status.get("app_env", "development")).title())
        c2.metric("SQLite Store", "Connected" if api_status.get("db_path") else "Offline")
        c3.metric("Tavily Search API", "Active" if api_status.get("has_tavily_key") else "Offline / Fallback")
        llm_status = "Gemini 2.5 Flash" if api_status.get("has_gemini_key") else (
            "OpenAI API" if api_status.get("has_openai_key") else "MockLLM (Offline Mode)"
        )
        c4.metric("LLM Provider", llm_status)


def render_plan_timeline(plan: dict[str, Any] | None) -> None:
    """Render the agent's multi-step execution plan with real-time status."""
    st.markdown("### Execution Plan & Progress")

    if not plan or not plan.get("steps"):
        st.markdown(
            '<div class="empty-state-box">'
            '<div class="empty-state-title">No Active Execution Plan</div>'
            '<div class="empty-state-desc">Enter a goal above and click <b>Run Personal Task Agent</b> to formulate an action strategy.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    steps = plan.get("steps", [])
    total_steps = len(steps)
    completed_steps = sum(1 for s in steps if s.get("status") == "completed")

    # Progress Bar
    progress_val = completed_steps / total_steps if total_steps > 0 else 0.0
    st.progress(
        progress_val,
        text=f"Progress: {completed_steps} of {total_steps} steps completed ({int(progress_val * 100)}%)",
    )

    # Step Cards
    status_icons = {
        "completed": "✓",
        "in_progress": "⋯",
        "failed": "✕",
        "skipped": "↷",
        "pending": "○",
    }

    for step in steps:
        step_id = step.get("step_id")
        desc = step.get("description", "No description")
        tool = step.get("tool_name", "unknown")
        status = str(step.get("status", "pending")).lower()
        args = step.get("tool_arguments", {})
        deps = step.get("dependencies", [])
        criteria = step.get("success_criteria", "Execution completes successfully.")

        icon = status_icons.get(status, "○")
        deps_html = f'<span class="tag-dep">Depends on #{deps}</span>' if deps else ""

        st.markdown(
            f'<div class="step-card {status}">'
            f'<div style="display: flex; justify-content: space-between; align-items: flex-start;">'
            f'<div><strong>{icon} Step {step_id}: {desc}</strong></div>'
            f'<div><span class="tag-tool">{tool}</span></div>'
            f'</div>'
            f'<div style="margin-top: 0.35rem; display: flex; gap: 0.5rem; align-items: center;">'
            f'<small style="color: #64748b;">Status: <b>{status.upper()}</b></small>'
            f'{deps_html}'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        with st.expander(f"Inspect Step {step_id} Parameters & Success Criteria", expanded=False):
            st.markdown(f"**Verification Criteria:** `{criteria}`")
            st.code(json.dumps(args, indent=2), language="json")


def render_task_board(
    tasks: list[dict[str, Any]],
    on_complete: Callable[[int], None],
    on_delete: Callable[[int], None],
    on_create: Callable[[str, str, str, str | None], None],
) -> None:
    """Render an interactive task board reading directly from SQLite."""
    st.markdown("### Task Management Board")

    # Add Task Form
    with st.expander("➕ Create New Task Manually", expanded=False):
        with st.form("manual_task_form", clear_on_submit=True):
            col1, col2 = st.columns([3, 1.2])
            with col1:
                new_title = st.text_input("Task Title", placeholder="e.g. Call artisan workshop in Madhubani")
                new_desc = st.text_area("Description (optional)", placeholder="Notes or instructions...", height=70)
            with col2:
                new_priority = st.selectbox("Priority", ["medium", "high", "urgent", "low"], index=0)
                new_due = st.date_input("Due Date (optional)", value=None)

            submitted = st.form_submit_button("Add Task to SQLite", use_container_width=True)
            if submitted:
                if new_title.strip():
                    on_create(new_title.strip(), new_desc.strip(), new_priority, str(new_due) if new_due else None)
                else:
                    st.warning("Task title cannot be empty.")

    if not tasks:
        st.markdown(
            '<div class="empty-state-box">'
            '<div class="empty-state-title">No Tasks in SQLite Store</div>'
            '<div class="empty-state-desc">Use the agent above or create a task manually to populate this board.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    # Filter tabs
    status_filter = st.radio(
        "Filter by Status:",
        ["All", "Pending", "In Progress", "Completed"],
        horizontal=True,
        label_visibility="collapsed",
    )

    filtered_tasks = tasks
    if status_filter != "All":
        target_status = status_filter.lower().replace(" ", "_")
        filtered_tasks = [t for t in tasks if t.get("status") == target_status]

    st.caption(f"Showing {len(filtered_tasks)} of {len(tasks)} tasks recorded in SQLite database.")

    for task in filtered_tasks:
        t_id = task["id"]
        t_title = task["title"]
        t_desc = task.get("description") or "No description provided."
        t_prio = str(task.get("priority", "medium")).lower()
        t_stat = str(task.get("status", "pending")).lower()
        t_due = task.get("due_date") or "None"

        with st.container():
            c1, c2, c3 = st.columns([4, 1.2, 1.2])
            with c1:
                st.markdown(
                    f'<div style="margin-bottom: 0.2rem;">'
                    f'<span class="prio-pill prio-{t_prio}">{t_prio}</span> '
                    f'<strong>#{t_id} — {t_title}</strong>'
                    f'</div>'
                    f'<div style="font-size: 0.82rem; color: #64748b;">{t_desc} &bull; Due: <code>{t_due}</code> &bull; Status: <b>{t_stat.upper()}</b></div>',
                    unsafe_allow_html=True,
                )

            with c2:
                if t_stat != "completed":
                    if st.button("Complete", key=f"comp_{t_id}", use_container_width=True):
                        on_complete(t_id)
                else:
                    st.markdown('<div style="text-align: center; color: #059669; font-weight: 600; padding-top: 0.3rem;">✓ Done</div>', unsafe_allow_html=True)

            with c3:
                if st.button("Delete", key=f"del_{t_id}", use_container_width=True):
                    on_delete(t_id)

            st.divider()


def render_execution_logs(logs: list[dict[str, Any]]) -> None:
    """Render chronological, expandable execution logs from SQLite."""
    st.markdown("### Execution Audit Trace")

    if not logs:
        st.markdown(
            '<div class="empty-state-box">'
            '<div class="empty-state-title">No Execution Logs Yet</div>'
            '<div class="empty-state-desc">Tool invocations, inputs, outputs, and verification checks will appear here in real time.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    st.caption(f"Displaying {len(logs)} persistent execution events from SQLite.")

    for log in reversed(logs):
        log_id = log.get("id")
        tool = log.get("tool_name", "system")
        status = log.get("status", "unknown").upper()
        step_desc = log.get("step_description") or f"Step ({tool})"
        created_at = log.get("created_at", "")
        attempt = log.get("attempt", 1)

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

        status_prefix = "✓" if status in ("SUCCESS", "VERIFIED") else ("✕" if status in ("ERROR", "FAILED", "REJECTED") else "⋯")

        with st.expander(f"{status_prefix} #{log_id} [{tool}] {step_desc} (Attempt {attempt})", expanded=False):
            st.caption(f"Timestamp: `{created_at}` | Verification Status: **{status}**")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Tool Arguments (Input):**")
                st.code(json.dumps(inputs, indent=2) if isinstance(inputs, dict) else str(inputs), language="json")
            with col2:
                st.markdown("**Outcome & Verification (Output):**")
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
        '<div class="hitl-title">⚠️ Human-in-the-Loop Checkpoint &bull; Confirmation Required</div>'
        f'<div style="font-size: 0.9rem; color: #78350f; margin-top: 0.35rem;">'
        f'The autonomous agent has paused on <b>Step {step_id}</b> before executing a sensitive tool. '
        f'{warning}'
        f'</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.container():
        st.write(f"**Target Operation:** `{tool_name}` — *{desc}*")
        st.markdown("**Prepared Tool Arguments:**")
        st.code(json.dumps(args, indent=2), language="json")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("✓ Approve & Execute Operation", type="primary", use_container_width=True):
                on_approve()
        with col2:
            if st.button("✕ Reject Operation", type="secondary", use_container_width=True):
                on_reject()


def render_executive_report(summary: dict[str, Any] | None) -> None:
    """Render the final executive summary report with export/download functionality."""
    st.markdown("### Executive Summary Report")

    if not summary:
        st.markdown(
            '<div class="empty-state-box">'
            '<div class="empty-state-title">No Executive Report Available</div>'
            '<div class="empty-state-desc">Run a goal to completion to generate a verifiable executive summary.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    goal = summary.get("goal", "")
    final_state = summary.get("final_state", "UNKNOWN")
    plan_sum = summary.get("plan_summary") or "N/A"
    total_steps = summary.get("total_steps", 0)
    completed = summary.get("completed_steps_count", 0)
    failed = summary.get("failed_steps_count", 0)
    metrics = summary.get("metrics", {})

    # High-level Metrics Cards
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(f'<div class="metric-box"><div class="metric-value">{completed}/{total_steps}</div><div class="metric-label">Completed Steps</div></div>', unsafe_allow_html=True)
    with m2:
        st.markdown(f'<div class="metric-box"><div class="metric-value">{metrics.get("tool_calls", 0)}</div><div class="metric-label">Tool Calls</div></div>', unsafe_allow_html=True)
    with m3:
        st.markdown(f'<div class="metric-box"><div class="metric-value">{metrics.get("retries", 0)}</div><div class="metric-label">Self-Healing Retries</div></div>', unsafe_allow_html=True)
    with m4:
        st.markdown(f'<div class="metric-box"><div class="metric-value">{metrics.get("replans", 0)}</div><div class="metric-label">Dynamic Replans</div></div>', unsafe_allow_html=True)

    st.markdown(f"**Target Goal:** {goal}")
    st.markdown(f"**Strategy Executed:** {plan_sum}")

    if summary.get("completed_steps"):
        st.markdown("**Verified Steps:**")
        for s in summary["completed_steps"]:
            st.markdown(f"- **Step {s['id']}:** {s['desc']} (`{s['tool']}`) — *Verified*")

    if summary.get("failed_steps"):
        st.markdown("**Failed or Unverified Steps:**")
        for s in summary["failed_steps"]:
            st.markdown(f"- **Step {s['id']}:** {s['desc']} (`{s['tool']}`) — *Failed*")

    # Clean Markdown Export
    report_md = (
        f"# MITHILANCHAL AI — Executive Task Report\n\n"
        f"**User Goal:** {goal}\n"
        f"**Final Status:** {final_state}\n"
        f"**Execution Strategy:** {plan_sum}\n\n"
        f"## Quantitative Execution Metrics\n"
        f"- Total Planned Steps: {total_steps}\n"
        f"- Completed & Verified Steps: {completed}\n"
        f"- Failed Steps: {failed}\n"
        f"- Tool Calls Dispatched: {metrics.get('tool_calls', 0)}\n"
        f"- Self-Healing Retries: {metrics.get('retries', 0)}\n"
        f"- Dynamic Replans: {metrics.get('replans', 0)}\n\n"
        f"## Step-by-Step Audit Breakdown\n"
        + "\n".join(f"- Step {s['id']}: {s['desc']} (Tool: `{s['tool']}`)" for s in summary.get("completed_steps", []))
        + "\n\n"
        f"---\n"
        f"*Report generated deterministically by MITHILANCHAL AI Autonomous Execution Engine.*\n"
    )

    st.download_button(
        label="📥 Download Verified Executive Report (Markdown)",
        data=report_md,
        file_name="mithilanchal_ai_executive_report.md",
        mime="text/markdown",
        use_container_width=True,
    )
