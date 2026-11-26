# MITHILANCHAL AI — Personal Task Agent

> **Homingo Hackathon (Agents Track A3: A personal staff for everyone)**  
> Built by a 2-member team.

**MITHILANCHAL AI** is an autonomous personal staff agent designed to take high-level natural language goals, deconstruct them into verified action plans, execute real tools (web search, SQLite task persistence, calendar scheduling), track progress with full observability, recover from failures with bounded retries, and pause for human confirmation before sensitive actions.

---

## Current Status: Phase 3 Completed (Agent Core & Autonomous Orchestrator)

- **Phase 1 (Foundation & Data Layer):** ✅ Complete (Thread-safe SQLite CRUD, Schema, Config)
- **Phase 2 (Tool Suite & Central Registry):** ✅ Complete (Tavily Search, Task Manager, Scheduler, Registry with HITL safety)
- **Phase 3 (Agent Core & Autonomous Orchestrator):** ✅ Complete (LLM abstraction, Structured Planner, Verifier, Bounded Retries, Dynamic Replanning, HITL Checkpoints)
- **Phase 4 (Streamlit Dashboard UI):** ⏳ Upcoming
- **Phase 5 (Polish, Demo & Pitch):** ⏳ Upcoming

---

## Project Structure

```
mithilanchal-ai/
├── .env.example              # Template for environment variables (safe defaults)
├── .gitignore                # Protects secrets, local DBs, caches, and virtual envs
├── requirements.txt          # Pinned dependencies (python-dotenv, pytest, tavily-python, pydantic, google-genai)
├── README.md                 # Project documentation and developer guide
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
    └── test_engine.py        # Autonomous engine, retries, replans & HITL tests (5 tests)
```

---

## Phase 3 Core Architecture

```
                                 User Goal
                                     │
                                     ▼
                             ┌───────────────┐
                             │  1. PLANNER   │
                             │ (Pydantic Plan│
                             │ + Validation) │
                             └───────┬───────┘
                                     │
                                     ▼
                        ┌─────────────────────────┐
                        │   2. EXECUTION ENGINE   │
                        │      State Machine      │
                        │(IDLE -> PLANNING -> ...)│
                        └────────────┬────────────┘
                                     │
                 ┌───────────────────┴───────────────────┐
                 │                                       │
       Approval Required?                                │
        ┌────────┴────────┐                              │
        │                 │                              │
     [ True ]          [ False ]                         │
        │                 │                              ▼
        ▼                 ▼                     ┌─────────────────┐
┌───────────────┐  ┌───────────────┐            │  TOOL REGISTRY  │
│    PAUSE:     │  │   DISPATCH    │ ─────────► │ (db, search,    │
│  WAITING_FOR_ │  │     TOOL      │            │  schedule)      │
│   APPROVAL    │  └───────┬───────┘            └────────┬────────┘
└───────┬───────┘          │                             │
        │                  ▼                             ▼
        │          ┌───────────────┐            ┌─────────────────┐
     Resume        │ 3. VERIFIER   │ ◄───────── │   TOOL RESULT   │
    (Approve/      │ Deterministic │            │                 │
     Reject)       │ Evidence Check│            └─────────────────┘
                   └───────┬───────┘
                           │
                 ┌─────────┴─────────┐
                 ▼                   ▼
            [ Verified ]         [ Failed ]
                 │                   │
                 ▼                   ▼
            Next Step /      Bounded Retry (<=3)
             COMPLETED               │
                           Exhausted? Replanning (<=2)
```

### Agent States
- `IDLE`: Engine ready for a new user goal.
- `PLANNING`: Deconstructing goal into structured steps with dependency mapping.
- `EXECUTING`: Dispatching registered tool.
- `VERIFYING`: Deterministically inspecting SQLite state, schedule validity, or search results.
- `RETRYING`: Automatically retrying failed steps (up to `MAX_RETRIES = 3`).
- `WAITING_FOR_APPROVAL`: Paused execution at sensitive tool boundary awaiting user confirmation.
- `COMPLETED`: All steps verified and executed successfully.
- `FAILED`: Execution terminated safely due to unrecoverable errors.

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

All **63 tests** run completely offline using MockLLM and temporary SQLite databases. No API keys or external network connections are required to run tests.
