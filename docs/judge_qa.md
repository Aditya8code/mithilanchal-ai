# MITHILANCHAL AI — Judge Q&A Preparation
**Hackathon:** Homingo Hackathon (Agents Track A3: A personal staff for everyone)  
**Team:** MITHILANCHAL (2-Member Team)

---

### Q1: Why is this an agent and not just a chatbot?
> **Answer:**  
> A chatbot takes user text, predicts the next tokens, and outputs text without affecting the external environment or verifying changes. MITHILANCHAL AI implements an autonomous execution loop: it decomposes goals into a multi-step dependency graph, invokes external tools (web search, SQLite database CRUD, schedule optimizer), checks physical ground truth through a deterministic verifier, recovers from failures via bounded retries and replanning, and records an immutable audit trace in SQLite.

---

### Q2: Why not just use an existing framework like LangChain or AutoGPT?
> **Answer:**  
> Many existing agent frameworks suffer from three systemic flaws: unbounded retry loops that exhaust API budgets, lack of independent ground-truth verification (relying on the LLM to self-grade its own output), and unsafe tool execution. We built MITHILANCHAL AI with architectural discipline: strict execution caps (max 8 steps, max 15 tool calls, max 3 retries), a code-level verifier that queries physical SQLite rows, and a fail-closed Human-in-the-Loop state machine.

---

### Q3: How does planning work under the hood?
> **Answer:**  
> The planner (`core/planner.py`) sends the goal, available tool schemas, and dependency rules to Google Gemini 2.5 Flash, which returns an `ExecutionPlan` validated against our Pydantic schema. The schema enforces that step IDs are sequential, tool names exist in our central registry, and dependencies only reference prior steps to prevent cycles. If the LLM is offline or unconfigured, an intelligent heuristic planner takes over, parsing intent, priorities, and deadlines deterministically.

---

### Q4: How are tools selected and dispatched?
> **Answer:**  
> All tools are registered in a centralized `ToolRegistry` (`core/tools/registry.py`) with metadata specifying parameter types, required fields, and authorization requirements (`requires_approval`). The planner selects tools based on task descriptions. Before execution, the engine validates arguments against the tool's schema. If valid, it dispatches the tool function (`search_web`, `tool_create_task`, `tool_generate_schedule`).

---

### Q5: How does verification work? Isn't that just another LLM prompt?
> **Answer:**  
> No, verification in MITHILANCHAL AI is 100% deterministic code in `core/verifier.py`. We never ask the LLM "Did this succeed?". When a task is created or updated, the verifier queries the SQLite database directly with `db_get_task(task_id)` and asserts title and priority match. When a schedule is generated, it runs an algorithm checking that no time intervals overlap (`start_i < end_j` and `start_j < end_i`). When a task is deleted, it confirms the row no longer exists.

---

### Q6: How do you prevent unsafe or destructive actions?
> **Answer:**  
> We enforce fail-closed authorization. In our registry, sensitive tools like `db_delete_task` have `requires_approval=True`. When the engine encounters such a tool, it transitions to `WAITING_FOR_APPROVAL` and pauses. In our test suite and UI, the database row is verified to remain intact while waiting. Only when the human clicks "Approve" is the tool executed. If rejected, the agent logs the rejection and replans safely without modifying the task.

---

### Q7: What happens when a tool fails or an API goes down?
> **Answer:**  
> We implemented a two-tier self-healing mechanism:  
> 1. **Bounded Retries:** The engine retries the failed step up to a strict limit of 3 attempts for transient errors.  
> 2. **Dynamic Replanning:** If retries exhaust, `replan()` preserves already-completed steps and prompts the planner to synthesize alternative downstream steps to still achieve the goal. If recovery fails, the engine exits cleanly into `FAILED` with a detailed audit log rather than crashing.

---

### Q8: What data is persisted, and where?
> **Answer:**  
> All data is persisted in a thread-safe SQLite database (`mithilanchal.db`) across three tables:  
> 1. `tasks`: Real user tasks with title, description, priority, status, and deadlines.  
> 2. `agent_plans`: Deconstructed execution plans with goal, JSON payload, and status.  
> 3. `execution_logs`: Immutable audit records of every tool call, input JSON, output JSON, verification status, attempt number, and timestamp.

---

### Q9: What are the current limitations of MITHILANCHAL AI?
> **Answer:**  
> First, the current UI is designed for a single active execution goal at a time per browser session. Second, persistent storage uses local SQLite, which is great for local personal staff but would require PostgreSQL for high-concurrency multi-tenant cloud deployments. Third, web search and live LLM reasoning depend on third-party API quotas, though our offline mock and heuristic fallbacks ensure 100% test and demo stability even without API keys.

---

### Q10: What was the biggest technical challenge during development?
> **Answer:**  
> State synchronization between the autonomous engine and the Streamlit reactive execution model. Because Streamlit re-executes the script on user interactions, maintaining pending Human-in-the-Loop approval state without dropping the active execution plan or re-running completed steps required careful session state binding (`_sync_engine_to_session`), ensuring approval tokens strictly match the pending step ID.

---

### Q11: How could this scale commercially?
> **Answer:**  
> Our modular architecture is built for scaling:  
> 1. **Data Layer:** Replace `database/db.py` SQLite calls with an async PostgreSQL or Supabase backend.  
> 2. **Worker Layer:** Offload the `ExecutionEngine` to background Celery or Redis queue workers so tasks execute asynchronously outside the web process.  
> 3. **Integrations:** Add OAuth 2.0 connectors for Google Calendar, Gmail, and Notion APIs so the agent interacts with existing enterprise software.

---

### Q12: What would you build next if you had another week?
> **Answer:**  
> First, live two-way sync with Google Calendar using OAuth, reading busy slots and inserting focus blocks directly. Second, persistent user memory (storing preferred working hours, recurring task categories, and habit preferences). Third, multi-agent collaboration where a research agent and a scheduling agent coordinate through the central tool registry.
