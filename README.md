# MITHILANCHAL AI — Personal Task Agent

> **Homingo Hackathon (Agents Track A3: A personal staff for everyone)**  
> Built by a 2-member team.

**MITHILANCHAL AI** is an autonomous personal staff agent designed to take high-level natural language goals, deconstruct them into verified action plans, execute real tools (web search, SQLite task persistence, calendar scheduling), track progress with full observability, recover from failures with bounded retries, and pause for human confirmation before sensitive actions.

---

## Current Status: Phase 2 Completed (Tool Suite & Registry)

- **Phase 1 (Foundation & Data Layer):** ✅ Complete (Thread-safe SQLite CRUD, Schema, Config)
- **Phase 2 (Tool Suite & Central Registry):** ✅ Complete (Tavily Search, Task Manager, Scheduler, Registry with HITL safety)
- **Phase 3 (Agent Core & Self-Healing Loop):** ⏳ Pending approval
- **Phase 4 (Streamlit Dashboard UI):** ⏳ Upcoming
- **Phase 5 (Polish, Demo & Pitch):** ⏳ Upcoming

---

## Project Structure

```
mithilanchal-ai/
├── .env.example              # Template for environment variables (safe defaults)
├── .gitignore                # Protects secrets, local DBs, caches, and virtual envs
├── requirements.txt          # Pinned dependencies (python-dotenv, pytest, tavily-python)
├── README.md                 # Project documentation and developer guide
│
├── core/
│   ├── __init__.py
│   ├── config.py             # Environment config loader and validator
│   └── tools/
│       ├── __init__.py       # Exports registry and ToolRegistry
│       ├── search_tool.py    # Tavily Web Search integration
│       ├── db_tool.py        # SQLite task management tool (CRUD + approval guard)
│       ├── schedule_tool.py  # Deterministic, priority-based schedule generator
│       └── registry.py       # Central tool registry, dispatcher & HITL safety gate
│
├── database/
│   ├── __init__.py           # Exports public database CRUD functions
│   ├── schema.sql            # SQLite DDL: tasks, agent_plans, execution_logs
│   └── db.py                 # Pure Python SQLite manager (parameterized queries)
│
└── tests/
    ├── __init__.py
    ├── test_db.py            # Unit tests for database layer (19 tests)
    ├── test_search_tool.py   # Unit tests for Tavily search tool (5 tests)
    ├── test_db_tool.py       # Unit tests for SQLite task tool (8 tests)
    ├── test_schedule_tool.py # Unit tests for schedule tool (5 tests)
    └── test_registry.py      # Unit tests for tool registry & approval enforcement (7 tests)
```

---

## Tool Suite Overview

All tools conform to a consistent, predictable return schema:
```json
{
  "success": true,
  "status": "completed",
  "data": {},
  "error": null,
  "requires_approval": false
}
```

### 1. Tavily Web Search Tool (`core/tools/search_tool.py`)
- **Tool Name:** `web_search`
- **Capabilities:** Performs live web searches via the official `tavily-python` SDK.
- **Output:** Standardized results list containing `title`, `url`, `content` (snippet), and `score`.
- **Safety:** Automatically masks API keys in error outputs and catches connection/auth errors cleanly.

### 2. SQLite Task Management Tool (`core/tools/db_tool.py`)
- **Tool Names:** `db_create_task`, `db_list_tasks`, `db_get_task`, `db_update_task`, `db_complete_task`, `db_delete_task`
- **Capabilities:** Reuses the Phase 1 database layer for creating, querying, updating, completing, and deleting tasks.
- **Human-in-the-Loop Guard:** `db_delete_task` is flagged with `requires_approval = True`. If invoked without explicit `approved=True`, deletion is blocked and a structured `approval_required` response is returned.

### 3. Schedule Planner Tool (`core/tools/schedule_tool.py`)
- **Tool Name:** `generate_schedule`
- **Capabilities:** Deterministically allocates tasks into non-overlapping daily time slots.
- **Logic:** Sorts tasks by priority (`urgent` $\to$ `high` $\to$ `medium` $\to$ `low`), respects buffer minutes, and moves tasks that exceed the available window to `unscheduled_tasks`.
- **Safety:** Clear disclaimer that generated outputs are proposed schedules and do not modify external calendars.

### 4. Central Tool Registry (`core/tools/registry.py`)
- **Central Dispatcher:** Validates required arguments and schema before calling any tool.
- **Enforces Safety Gate:** Blocks execution of sensitive actions if `approved=False`.
- **Security:** Prevents arbitrary code execution by restricting invocations strictly to pre-registered functions.

---

## Setup & Running Tests

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.13)

### 2. Environment Setup
```bash
# Activate virtual environment
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Run the Complete Test Suite
```bash
pytest tests/ -v
```

All 44 tests execute offline using mocks and temporary databases. No external API keys or network access are needed to run tests!
