# MITHILANCHAL AI — Personal Task Agent

> **Homingo Hackathon (Agents Track A3: A personal staff for everyone)**  
> Built by a 2-member team.

**MITHILANCHAL AI** is an autonomous personal staff agent designed to take high-level natural language goals, deconstruct them into verified action plans, execute real tools (web search, SQLite task persistence, calendar scheduling), track progress with full observability, recover from failures with bounded retries, and pause for human confirmation before sensitive actions.

---

## Current Status: Phase 4 Completed (Streamlit UI & Interactive Dashboard)

- **Phase 1 (Foundation & Data Layer):** ✅ Complete (Thread-safe SQLite CRUD, Schema, Config)
- **Phase 2 (Tool Suite & Central Registry):** ✅ Complete (Tavily Search, Task Manager, Scheduler, Registry with HITL safety)
- **Phase 3 (Agent Core & Autonomous Orchestrator):** ✅ Complete (LLM abstraction, Structured Planner, Verifier, Bounded Retries, Dynamic Replanning, HITL Checkpoints)
- **Phase 4 (Streamlit UI & Interactive Dashboard):** ✅ Complete (Live Planning Timeline, SQLite Task Board, Execution Log Viewer, HITL Approval Panel, Executive Reports)
- **Phase 5 (Polish, Demo & Pitch):** ⏳ Upcoming

---

## Project Structure

```
mithilanchal-ai/
├── .env.example              # Template for environment variables (safe defaults)
├── .gitignore                # Protects secrets, local DBs, caches, and virtual envs
├── requirements.txt          # Pinned dependencies (streamlit, pydantic, google-genai, tavily, pytest)
├── README.md                 # Project documentation and developer guide
├── streamlit_app.py          # Primary Streamlit application entry point
├── app.py                    # Dual-mode launcher (streamlit run app.py / python app.py)
│
├── ui/
│   ├── __init__.py
│   ├── styles.css            # Custom CSS styling (badges, timelines, metric cards)
│   ├── components.py         # Streamlit UI presentation widgets
│   └── dashboard.py          # Dashboard state coordinator & event handlers
│
├── core/
│   ├── __init__.py
│   ├── config.py             # Environment config loader and validator
│   ├── llm.py                # Unified LLM abstraction (Gemini, OpenAI, MockLLM)
│   ├── planner.py            # Structured Pydantic planner with dependency validation
│   ├── verifier.py           # Deterministic verification layer (DB, schedule, web search)
│   ├── engine.py             # Autonomous execution engine with state machine & bounded retries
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
    ├── test_db.py            # Database CRUD and error handling (19 tests)
    ├── test_search_tool.py   # Tavily web search tool tests (5 tests)
    ├── test_db_tool.py       # SQLite task management tool tests (8 tests)
    ├── test_schedule_tool.py # Deterministic schedule generator tests (5 tests)
    ├── test_registry.py      # Central tool registry & HITL tests (7 tests)
    ├── test_llm.py           # LLM interface and auth tests (4 tests)
    ├── test_planner.py       # Structured planner & dependency validation tests (4 tests)
    ├── test_verifier.py      # Deterministic verifier tests (6 tests)
    ├── test_engine.py        # Autonomous engine, retries, replans & HITL tests (5 tests)
    └── test_ui.py            # Streamlit dashboard & session state tests (3 tests)
```

---

## Launching the Application Locally

```bash
# 1. Activate virtual environment
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# 2. Run the Streamlit application
streamlit run streamlit_app.py
```
*(You can also run `streamlit run app.py`)*

The dashboard will open in your browser at `http://localhost:8501`.

---

## Dashboard Features

1. **Goal Input & Quick Templates:** Submit natural language tasks or click quick presets (Mithila Art Trip, DBMS Study Plan, Hackathon Prep).
2. **Real-time Planning Timeline:** Visual cards for each planned step, showing tool name, arguments, dependencies, status, and verification criteria.
3. **Interactive SQLite Task Board:** Direct live view of SQLite tasks. Create tasks manually, mark them completed, or delete tasks with confirmation.
4. **Human-in-the-Loop (HITL) Approval Interface:** When the agent plans a sensitive action (e.g., deleting a task), it halts and displays an amber approval panel. Click **Approve & Proceed** or **Reject Action** to resume execution.
5. **Real-Time Execution Logs:** Complete audit trail of tool invocations, inputs, outputs, and verification outcomes.
6. **Executive Summary Report:** Generates a summary report of goal, steps, tool calls, and retries with a one-click Markdown download button.

---

## Running the Complete Test Suite

```bash
pytest tests/ -v
```

All **66 tests** across Phases 1, 2, 3, and 4 pass completely offline using mocks and temporary databases.
