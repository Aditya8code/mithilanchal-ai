# MITHILANCHAL AI — Hackathon Submission Descriptions
**Hackathon:** Homingo Hackathon  
**Track:** Agents Track A3 — A personal staff for everyone  
**Team:** MITHILANCHAL (2-Member Team)

---

## 1. Project Tagline
> **MITHILANCHAL AI** — *Your Personal AI Task Agent: Plans, Executes, Verifies, and Recovers.*

---

## 2. 100-Word Summary (For Quick Judging Cards)
MITHILANCHAL AI is an autonomous personal staff agent designed to bridge the gap between intention and verified execution. Traditional chatbots talk about tasks but hallucinate actions without touching real systems. MITHILANCHAL AI takes natural-language goals, constructs structured Pydantic execution plans, dispatches real tools (Tavily web search, SQLite task persistence, and conflict-free schedule optimization), and deterministically verifies outcomes against physical database rows. When tools fail, it self-heals with bounded retries and dynamic replanning. Sensitive actions halt at a fail-closed Human-in-the-Loop gate for explicit user confirmation, providing full transparency with an immutable execution audit trail.

---

## 3. 200-Word Comprehensive Description (For Portal Project Overview)
Everyday productivity is fragmented across search engines, to-do apps, and calendar scheduling. Conversational LLMs discuss productivity, but they cannot reliably execute: they hallucinate that tasks were created, grade their own homework, and risk running destructive operations without oversight.

MITHILANCHAL AI solves this as an autonomous personal staff agent built on an agentic lifecycle: Understand, Plan, Execute, Verify, and Report.

Users submit high-level goals in plain English. The agent converts them into validated, dependency-checked Pydantic execution plans. It uses registered tools:
1. **Real-time Web Search** via Tavily with relevance scoring.
2. **Persistent Task Management** via thread-safe SQLite CRUD with parameterized queries.
3. **Daily Schedule Optimization** guaranteeing non-overlapping focus blocks.

Crucially, the agent never assumes success: a deterministic code verifier inspects external SQLite records and mathematical schedule geometry before marking steps complete. Transient errors trigger bounded retries (up to 3) and dynamic replanning (up to 2) preserving completed progress. Sensitive operations like task deletion halt at a fail-closed Human-in-the-Loop gate until the user explicitly approves or rejects them.

With 71 automated tests passing offline and a modern 3-tab Streamlit dashboard, MITHILANCHAL AI delivers autonomy with accountability.

---

## 4. Problem Statement
Knowledge workers lose significant time context-switching between search engines for information, task managers for tracking, and calendars for scheduling. While modern Large Language Models can answer questions conversationally, they suffer from critical execution flaws:
- **Hallucinated Action:** Claiming "I have scheduled your meeting" without touching any database or API.
- **Zero Independent Verification:** Grading their own output rather than asserting real-world state.
- **Unbounded Failure Loops:** Crashing or looping endlessly when an API fails or returns unexpected data.
- **Unsafe Destructive Execution:** Deleting records or modifying files without human consent.

---

## 5. Proposed Solution
MITHILANCHAL AI is a personal staff agent that executes real actions in the real world:
- Accepts natural language goals and constructs validated Directed Acyclic Graph (DAG) plans.
- Dispatches registered tools through a central registry.
- Independently asserts ground truth (querying SQLite database tables and checking mathematical constraints).
- Self-heals with bounded retries and dynamic replanning when tools fail.
- Enforces fail-closed human checkpoints for sensitive actions.
- Logs all actions to an immutable execution history table.

---

## 6. Key Features
- **Natural Language Goal Decomposition:** Structured Pydantic execution plans with DAG cycle checks.
- **Real-Time Web Search (`web_search`):** Tavily SDK integration with snippet extraction and scoring.
- **Thread-Safe SQLite Persistence (`db_*`):** Parameterized queries managing task lifecycles.
- **Conflict-Free Schedule Optimizer (`generate_schedule`):** Mathematical non-overlap guarantees.
- **Deterministic Verifier:** Direct SQL queries and geometric proofs instead of LLM self-grading.
- **Fail-Closed Human-in-the-Loop Gate:** Blocks destructive operations until explicit approval.
- **Bounded Self-Healing:** Max 3 retries and max 2 replans preserving completed steps.
- **Modern Streamlit Dashboard:** 3-tab workspace with live cards and Markdown report export.

---

## 7. Technology Stack
- **Frontend:** Streamlit 1.67+, Custom CSS (Linear/Notion-inspired design).
- **Core Orchestration:** Python 3.13, Pydantic 2.14, Finite State Machine.
- **LLM Engine:** Google GenAI SDK (`gemini-2.5-flash`) with MockLLM offline fallback.
- **Tool Suite:** Tavily Python SDK 0.8.5, SQLite3.
- **Testing:** Pytest 9.2.0 (71 tests passing, 100% offline reliability).

---

## 8. What Makes MITHILANCHAL AI Innovative
1. **Independent Verification vs. Self-Attestation:** The agent does not trust the LLM's own claim of success. It verifies state changes deterministically in the external environment.
2. **Fail-Closed Safety by Design:** Human approval is enforced at the state-machine and tool-registry code levels, making it impossible for the LLM to bypass safety checks.
3. **Resilient Offline Architecture:** Fully functional offline with zero API keys using deterministic heuristics and mock models, ensuring reliable local execution.
