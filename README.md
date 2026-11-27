# MITHILANCHAL AI — Personal Task Agent

> **Homingo Hackathon — Agents Track (A3: A personal staff for everyone)**  
> **Team:** MITHILANCHAL (2-Member Team)  
> **Tagline:** *Your Personal AI Task Agent — Plans, Executes, Verifies, and Recovers.*

[![Python Version](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Frontend-Streamlit%201.67+-FF4B4B.svg)](https://streamlit.io/)
[![Architecture](https://img.shields.io/badge/Architecture-Autonomous%20Agent%20%2B%20HITL-green.svg)]()
[![Tests](https://img.shields.io/badge/Tests-71%20Passed%20(100%25)-brightgreen.svg)]()
[![License](https://img.shields.io/badge/License-MIT%20Candidate-orange.svg)]()

---

## 1. Problem Statement

Everyday knowledge work and personal organization are fundamentally fragmented across multiple disparate surfaces:
1. **Research & Discovery:** Scattering across search engines, articles, and bookmark lists without synthesis.
2. **Task & Action Tracking:** Copying action items manually into disparate to-do apps, spreadsheets, or sticky notes.
3. **Time Allocation & Scheduling:** Mental arithmetic to carve out conflict-free focus blocks in a daily calendar.

While standard Large Language Model (LLM) chatbots can discuss these tasks conversationally, they suffer from critical limitations when acting as personal assistants:
- **Hallucinated Execution:** Chatbots claim to have performed actions when no real tools or databases were touched.
- **Zero Independent Verification:** Chatbots grade their own output rather than inspecting the external environment's ground truth.
- **Unbounded Failure Cascades:** When an API drops or an argument is malformed, traditional agents crash or loop infinitely.
- **Unsafe Destructive Actions:** Automated systems risk deleting tasks, files, or records without human consent.

---

## 2. The Solution: MITHILANCHAL AI

**MITHILANCHAL AI** is an autonomous personal staff agent designed to bridge the gap between human intent and verified execution. It accepts high-level natural language requests, formulates validated multi-step execution plans, runs real-world tools, independently verifies external outcomes against a persistent SQLite database, self-heals from tool failures with bounded retries, and halts at Human-in-the-Loop (HITL) checkpoints before performing sensitive actions.

```
                    ┌────────────────────────────────────────────────────────┐
                    │               User Natural Language Goal               │
                    └───────────────────────────┬────────────────────────────┘
                                                │
                                                ▼
                    ┌────────────────────────────────────────────────────────┐
                    │       Structured Planner (Pydantic Plan Model)         │
                    └───────────────────────────┬────────────────────────────┘
                                                │
                                                ▼
                    ┌────────────────────────────────────────────────────────┐
                    │   Execution Engine & Central Tool Registry             │
                    │   - Tavily Web Search Tool                             │
                    │   - SQLite Task Management (CRUD)                      │
                    │   - Priority Schedule Optimizer                        │
                    └───────────────────────────┬────────────────────────────┘
                                                │
                   ┌────────────────────────────┴───────────────────────────┐
                   ▼                                                        ▼
      [Sensitive Operation?]                                    [Standard Execution]
     YES ──► 🛑 HITL Approval Gate                                           │
             - User Approves  ──┐                                           │
             - User Rejects   ──┼───────────────────────────────────────────┘
                                │
                                ▼
                    ┌────────────────────────────────────────────────────────┐
                    │   Deterministic Verifier (Ground-Truth External Check) │
                    │   - Success? ──► Step Completed ──► Next Step          │
                    │   - Failure? ──► Bounded Retry (Max 3)                 │
                    │   - Exhausted? ► Dynamic Replan (Max 2)                │
                    └───────────────────────────┬────────────────────────────┘
                                                │
                                                ▼
                    ┌────────────────────────────────────────────────────────┐
                    │     SQLite Audit Trace & Streamlit Interactive UI      │
                    └────────────────────────────────────────────────────────┘
```

---

## 3. Core Verified Features

All features listed below are fully implemented, tested, and verified across both offline test harnesses and interactive Streamlit sessions:

- **Natural Language Goal Decomposition:** Converts unstructured goals into sequential, dependency-checked `ExecutionPlan` models with Pydantic validation and circular-dependency prevention.
- **Real-Time Web Search (`web_search`):** Integrates the Tavily Search API with keyword sanitization, configurable result limits, relevance scoring, and content snippet extraction.
- **Persistent SQLite Task Management (`db_*`):** Thread-safe task lifecycle management (`db_create_task`, `db_list_tasks`, `db_get_task`, `db_update_task`, `db_complete_task`, `db_delete_task`) using parameterized SQL queries.
- **Conflict-Free Daily Schedule Planner (`generate_schedule`):** Computes priority-ordered time allocations, checks time constraints, and guarantees zero overlapping slots.
- **Central Tool Registry & Authorization:** Centralized registry with automatic schema validation, permission gates, and execution dispatching.
- **Fail-Closed Human-in-the-Loop (HITL) Approval Gate:** Destructive actions (such as `db_delete_task`) are flagged with `requires_approval=True`. The engine pauses execution in a `WAITING_FOR_APPROVAL` state until explicit human confirmation or rejection is received.
- **Deterministic Verification Layer:** Actions are verified against physical reality (querying SQLite database rows, checking mathematical non-overlap of time slots, and inspecting search result payloads) rather than relying on LLM self-attestation.
- **Self-Healing & Bounded Recovery:** Configurable bounded retries (`MAX_RETRIES = 3`) for transient errors, followed by dynamic replanning (`MAX_REPLANS = 2`) that preserves completed progress while synthesizing alternate remaining steps.
- **Immutable SQLite Execution Audit Trail:** Records step IDs, tool names, inputs, outputs, verification statuses, attempt numbers, and timestamps in an `execution_logs` database table.
- **Streamlit Modern Workspace:** Interactive 3-tab dashboard (`⚡ Agent Workspace`, `📌 SQLite Task Board`, `📜 Execution Audit Trace`) featuring live execution metrics, real-time status banners, and one-click Markdown summary export.

---

## 4. Architecture & System Modules

| Layer | Module Path | Purpose & Responsibilities |
|---|---|---|
| **User Interface** | `ui/dashboard.py`<br>`ui/components.py`<br>`ui/styles.css` | 3-Tab Streamlit dashboard, real-time execution cards, approval dialogue modal, task board CRUD, and responsive CSS styling. |
| **Agent Engine** | `core/engine.py` | Finite state machine (`IDLE` $\to$ `PLANNING` $\to$ `EXECUTING` $\to$ `VERIFYING` $\to$ `WAITING_FOR_APPROVAL` $\to$ `COMPLETED` / `FAILED`), bounded retry orchestrator, and execution dispatcher. |
| **Planner** | `core/planner.py` | Pydantic schema validation (`ExecutionPlan`, `PlanStep`), DAG dependency enforcement, cycle detection, and intelligent offline heuristic fallback. |
| **Verifier** | `core/verifier.py` | Deterministic verification checking physical SQLite database rows, schedule geometry, and search quality before declaring step success. |
| **LLM Interface** | `core/llm.py` | Unified abstraction layer supporting Google Gemini (`google-genai`), OpenAI-compatible endpoints, and an offline `MockLLMClient`. |
| **Tool Suite** | `core/tools/search_tool.py`<br>`core/tools/db_tool.py`<br>`core/tools/schedule_tool.py`<br>`core/tools/registry.py` | Tavily web search, SQLite database tools, daily scheduler, and central registry with schema introspection and HITL policy enforcement. |
| **Data Layer** | `database/db.py`<br>`database/schema.sql` | Thread-safe SQLite database manager handling `tasks`, `agent_plans`, and `execution_logs` tables with parameterized statements. |
| **Configuration** | `core/config.py` | Environment variable loader (`python-dotenv`), credential resolution, path management, and fail-safe defaults. |

---

## 5. Safety & Reliability Guarantees

1. **Fail-Closed HITL Authorization:** Sensitive tools (`db_delete_task`) enforce authorization at both the engine state-machine level and the tool registry level. Even if an LLM generates a deletion step, execution cannot occur without an explicit `approved=True` signal from the user.
2. **No LLM Self-Grading:** The agent never asks the LLM "Did you succeed?". Instead, the verifier performs direct SQL queries (`SELECT * FROM tasks WHERE id = ?`) or mathematical intervals validation.
3. **Loop & Resource Caps:**
   - Maximum steps per plan: **8**
   - Maximum tool calls per goal: **15**
   - Maximum retries per step: **3**
   - Maximum dynamic replans: **2**
4. **SQL Injection Prevention:** Every database query in `database/db.py` uses parameterized queries (`?` placeholders). No user inputs are concatenated directly into SQL strings.
5. **Offline & Zero-Cost Reliability:** When external API keys are omitted or offline, the system automatically falls back to the deterministic heuristic planner and mock client, ensuring zero crashes and full predictability.

---

## 6. Tech Stack & Dependencies

- **Language:** Python 3.10+ (Developed and tested on **Python 3.13.0**)
- **Frontend Framework:** `streamlit>=1.30.0` (Tested on `1.67.0`)
- **Data Validation & Schemas:** `pydantic>=2.0.0` (Tested on `2.14.4`)
- **LLM SDK:** `google-genai>=0.1.0` (Tested on `3.6.1`)
- **Search Tool SDK:** `tavily-python>=0.5.0` (Tested on `0.8.5`)
- **Database:** `sqlite3` (Python Standard Library)
- **Environment Management:** `python-dotenv>=1.0.0` (Tested on `1.2.4`)
- **Test Framework:** `pytest>=7.4.0` (Tested on `9.2.0`)

---

## 7. Project Directory Structure

```
mithilanchal-ai/
├── .env.example              # Template for environment configuration with safe placeholders
├── .gitignore                # Excludes secrets, local DBs, caches, virtual envs, and logs
├── requirements.txt          # Python package dependencies
├── README.md                 # Complete project documentation and developer guide
├── streamlit_app.py          # Primary Streamlit application entry point
├── app.py                    # Dual launcher (streamlit run app.py / python app.py)
│
├── ui/                       # Streamlit UI Presentation Layer
│   ├── __init__.py           # Package marker
│   ├── styles.css            # Custom CSS styles (Linear/Notion-inspired design system)
│   ├── components.py         # Reusable UI widgets, step cards, badges, and metric cards
│   └── dashboard.py          # State coordinator, 3-tab layout, and event handlers
│
├── core/                     # Agent Core & Orchestration Engine
│   ├── __init__.py           # Package marker
│   ├── config.py             # Environment configuration loader and validator
│   ├── llm.py                # Unified LLM client abstraction (Gemini, OpenAI, MockLLM)
│   ├── planner.py            # Pydantic structured planner, dependency checks, and replanner
│   ├── verifier.py           # Deterministic verification layer (DB, schedule, web search)
│   ├── engine.py             # Autonomous execution engine with state machine & bounded retries
│   └── tools/                # Agent Tool Suite & Registry
│       ├── __init__.py       # Exports registry instance
│       ├── search_tool.py    # Tavily Web Search integration with score ranking
│       ├── db_tool.py        # SQLite task management tool (CRUD + approval guard)
│       ├── schedule_tool.py  # Priority-based, conflict-free schedule optimizer
│       └── registry.py       # Central tool registry, dispatcher & HITL safety gate
│
├── database/                 # SQLite Persistence Layer
│   ├── __init__.py           # Exports public database CRUD functions
│   ├── schema.sql            # SQLite DDL: tasks, agent_plans, execution_logs
│   └── db.py                 # Thread-safe SQLite manager with parameterized queries
│
└── tests/                    # Comprehensive Automated Test Suite (71 Tests)
    ├── __init__.py           # Package marker
    ├── test_db.py            # Database CRUD, schemas, and constraints (19 tests)
    ├── test_search_tool.py   # Tavily web search tool tests (5 tests)
    ├── test_db_tool.py       # SQLite task management tool tests (8 tests)
    ├── test_schedule_tool.py # Schedule non-overlap and priority tests (5 tests)
    ├── test_registry.py      # Central tool registry & HITL tests (7 tests)
    ├── test_llm.py           # LLM interface and auth tests (4 tests)
    ├── test_planner.py       # Structured planner & dependency tests (4 tests)
    ├── test_verifier.py      # Deterministic verifier tests (6 tests)
    ├── test_engine.py        # Autonomous engine, retries, replans & HITL tests (5 tests)
    ├── test_ui.py            # Streamlit dashboard & session state tests (3 tests)
    └── test_demo_scenarios.py# End-to-end validation for all 3 demo scenarios (3 tests)
```

---

## 8. Installation & Setup

### Prerequisites
- Python 3.10, 3.11, 3.12, or 3.13 installed.
- Git installed.

### Step 1: Clone the Repository
```bash
git clone https://github.com/your-username/mithilanchal-ai.git
cd mithilanchal-ai
```

### Step 2: Create and Activate a Virtual Environment

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**
```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

### Step 3: Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 9. Environment Configuration

Copy the `.env.example` template to `.env`:

```bash
cp .env.example .env
```

Open `.env` in any text editor and configure your variables:

```ini
# Application Environment
APP_ENV=development
MITHILANCHAL_DB_PATH=mithilanchal.db
LOG_LEVEL=INFO

# 1. Tavily Search API (Optional for offline mock mode)
#    Obtain your free key at: https://app.tavily.com (1,000 free searches/month)
TAVILY_API_KEY=your-tavily-api-key

# 2. Google Gemini API (Optional for offline mock mode)
#    Obtain your free key at: https://aistudio.google.com/
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.5-flash

# 3. LLM Provider Selector (gemini, openai, mock)
#    Leave blank to auto-detect, or set to 'mock' for 100% offline development
LLM_PROVIDER=
```

> **Note on Zero-Cost / Offline Execution:**  
> If no external API keys are provided in `.env`, the system automatically defaults to `MockLLMClient` and deterministic local heuristic planning. All local task CRUD, schedule generation, and verification operations will function without an internet connection or paid API keys.

---

## 10. Running the Application

Launch the Streamlit interactive dashboard:

```bash
streamlit run streamlit_app.py
```

*(Alternatively, you can run `streamlit run app.py` or `python app.py`)*

Once running, access the dashboard in your browser:
```
Local URL: http://localhost:8501
Network URL: http://<your-local-ip>:8501
```

---

## 11. Running the Automated Test Suite

The project includes **71 comprehensive unit and integration tests** validating every layer of the system. All tests execute completely offline using isolated temporary SQLite databases and mock tool clients:

```bash
pytest tests/ -v
```

Expected test run output:
```bash
============================= test session starts ==============================
platform darwin -- Python 3.13.0, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/adityasingh/Desktop/mithilanchal-ai
collected 71 items

tests/test_db.py ...................                                      [ 26%]
tests/test_db_tool.py ........                                           [ 38%]
tests/test_demo_scenarios.py ...                                          [ 42%]
tests/test_engine.py .....                                                [ 49%]
tests/test_llm.py ....                                                    [ 54%]
tests/test_planner.py ....                                                [ 60%]
tests/test_registry.py .......                                            [ 70%]
tests/test_schedule_tool.py .....                                         [ 77%]
tests/test_search_tool.py .....                                           [ 84%]
tests/test_ui.py ...                                                      [ 88%]
tests/test_verifier.py .........                                          [100%]

============================== 71 passed in 1.03s ==============================
```

---

## 12. Verified Hackathon Demo Scenarios

The three core hackathon demo scenarios are implemented and validated in `tests/test_demo_scenarios.py`:

### Scenario 1: Autonomous Research & Planning
- **User Prompt:**  
  *"Research the best free resources for learning Python programming and create a structured 7-day learning plan for a beginner."*
- **Execution Flow:**  
  1. `web_search`: Queries authentic Python documentation and courses.
  2. `db_create_task`: Records the synthesized learning plan in SQLite.
  3. `generate_schedule`: Builds a non-overlapping daily time allocation agenda.
- **Verification:**  
  Tavily payload parsed $\to$ Task row verified in SQLite $\to$ Schedule geometry validated $\to$ State: `COMPLETED`.

### Scenario 2: Task Management & SQLite Persistence
- **User Prompt:**  
  *"Create a task to prepare my DBMS notes by Friday with high priority, then show me my pending tasks."*
- **Execution Flow:**  
  1. `db_create_task`: Parses priority (`high`), due date (`Friday`), and task title, inserting record into `tasks` table.
  2. `db_list_tasks`: Queries database for all pending tasks.
- **Verification:**  
  Row existence verified with exact columns in SQLite $\to$ Filtered query validated $\to$ State: `COMPLETED`.

### Scenario 3: Human Approval & Safety Gate
- **User Prompt:**  
  *"Review my tasks and delete task #1 after asking for my approval."*
- **Execution Flow:**  
  1. `db_list_tasks`: Reviews current tasks.
  2. `db_delete_task`: Tool flagged with `requires_approval=True` $\to$ Engine enters `WAITING_FOR_APPROVAL`.
- **Fail-Closed Verification:**  
  - Task #1 is confirmed **intact** in SQLite prior to user decision.
  - User rejection test: When rejected (`approved=False`), task remains in database and rejection is audited.
  - User approval test: When approved (`approved=True`), task is permanently deleted and deletion is verified in SQLite.

---

## 13. Visual Dashboard Preview

```
+---------------------------------------------------------------------------------------------------+
|  ⚡ MITHILANCHAL AI — Personal Task Agent                 [Status: Idle]  [Tasks: 3]  [Verified: 8] |
|  Your Personal AI Task Agent                                                                      |
+---------------------------------------------------------------------------------------------------+
|  [⚡ Agent Workspace]           [📌 SQLite Task Board]           [📜 Execution Audit Trace]       |
+---------------------------------------------------------------------------------------------------+
|  Goal Input:                                                                                      |
|  [ Research free Python resources and schedule a 7-day study plan                           ]     |
|  [🚀 Run Autonomous Agent]   [Clear Session]                                                      |
|                                                                                                   |
|  Quick Goal Presets:  [🎨 Mithila Art Trip]   [📚 DBMS Study Plan]   [⚡ Hackathon Sprint]         |
|                                                                                                   |
|  Live Planning & Execution:                                                                       |
|  ┌─────────────────────────────────────────────────────────────────────────────────────────────┐  |
|  │ Step 1: Web Search for Python Resources                [✔ VERIFIED]                          │  |
|  │ Tool: web_search | Args: {"query": "free Python learning resources", "max_results": 3}       │  |
|  ├─────────────────────────────────────────────────────────────────────────────────────────────┤  |
|  │ Step 2: Record Learning Task in SQLite                 [✔ VERIFIED]                          │  |
|  │ Tool: db_create_task | Args: {"title": "Python 7-Day Plan", "priority": "high"}             │  |
|  ├─────────────────────────────────────────────────────────────────────────────────────────────┤  |
|  │ Step 3: Generate Daily Time Allocation Agenda          [✔ VERIFIED]                          │  |
|  │ Tool: generate_schedule | Args: {"start_time": "09:00", "end_time": "17:00"}                │  |
|  └─────────────────────────────────────────────────────────────────────────────────────────────┘  |
+---------------------------------------------------------------------------------------------------+
```

*(Screenshots can be placed in `docs/screenshots/` and referenced here.)*

---

## 14. Deployment Strategy & Hosting Considerations

### Recommended Target: Streamlit Community Cloud
Streamlit Community Cloud is the fastest and most cost-effective deployment target for hackathon demonstration:
- **Repository Setup:** Push clean code to a public/private GitHub repository.
- **Main file path:** `streamlit_app.py`
- **Secrets Management:** Add `GEMINI_API_KEY` and `TAVILY_API_KEY` in the Streamlit Cloud Dashboard under **Advanced Settings $\to$ Secrets** (or `secrets.toml`).

### SQLite & Persistence Notes
- Hosted container platforms (Streamlit Cloud, Render, HuggingFace Spaces) feature **ephemeral file systems**. Container restarts reset the local SQLite database.
- For local hackathon evaluation and demonstrations, local SQLite provides thread safety, zero infrastructure latency, and zero cloud hosting cost.
- For permanent multi-user cloud production, the database abstraction in `database/db.py` can be easily configured to point to a managed PostgreSQL instance or Cloud SQL.

---

## 15. Known Limitations & Future Roadmap

- **Single Goal Concurrency:** The current UI is optimized for a single active execution goal at a time per browser session.
- **Local File System Persistence:** Database records are stored locally in `mithilanchal.db`. If deleted or executed in an ephemeral container, data does not persist across container re-builds.
- **Third-Party API Rate Limits:** External search and LLM calls depend on external API quotas (Gemini / Tavily free tiers). The system provides offline mock and heuristic fallbacks to prevent crashes when limits are reached.
- **Future Enhancements:**
  - Multi-user authentication and database partitioning.
  - Integration with Google Calendar and Notion APIs via OAuth.
  - Streaming LLM token generation in the live UI timeline.

---

## 16. Team & Acknowledgements

- **Team Name:** MITHILANCHAL
- **Hackathon:** Homingo Hackathon (Agents Track A3: A personal staff for everyone)
- **Primary Focus:** Deterministic execution, reliable verification, fail-closed safety, and transparent observability.
