# MITHILANCHAL AI — Scene-by-Scene Recording Storyboard
**Hackathon Demo Recording Guide**  
**Total Target Time:** 2 Minutes 30 Seconds

---

### Scene 1: Problem & Title Hook
- **Time:** 0:00 – 0:15 (15 seconds)
- **Screen to Open:** Slide 1 / Title graphic or browser with app closed.
- **Action to Perform:** Show title graphic with smooth fade-in.
- **Exact Text to Enter:** None.
- **UI Element to Click:** None.
- **What Appears:** Title: `MITHILANCHAL AI — Your Personal AI Task Agent`, Team MITHILANCHAL, Track A3.
- **Capture Focus:** High-contrast title card, centered framing.
- **Narration:** Hook describing everyday productivity fragmentation and ordinary chatbot limitations.
- **Recovery Action:** If audio slips, re-record this 15-second opening cleanly before capturing the screen.

---

### Scene 2: Dashboard Overview & Workspace
- **Time:** 0:15 – 0:30 (15 seconds)
- **Screen to Open:** `http://localhost:8501` (Clean Streamlit session).
- **Action to Perform:** Hover cursor over the 3 tabs: `⚡ Agent Workspace`, `📌 SQLite Task Board`, `📜 Execution Audit Trace`.
- **Exact Text to Enter:** None.
- **UI Element to Click:** Briefly click Tab 2, then click back to Tab 1 (`⚡ Agent Workspace`).
- **What Appears:** Workspace header showing `Status: Idle`, task metric counters, and the goal input box.
- **Capture Focus:** Clean, Linear-inspired dark UI with emerald green accents.
- **Narration:** Introduce the agentic lifecycle: understand, plan, execute, verify, report.
- **Recovery Action:** If Streamlit shows stale session state, click `Clear Session` or refresh the browser.

---

### Scene 3: Scenario 1 — Autonomous Research & Planning
- **Time:** 0:30 – 1:15 (45 seconds)
- **Screen to Open:** Tab 1 (`⚡ Agent Workspace`).
- **Action to Perform:** Enter the validated research goal.
- **Exact Text to Enter:**  
  `Research the best free resources for learning Python programming and create a structured 7-day learning plan for a beginner.`
- **UI Element to Click:** `[🚀 Run Autonomous Agent]` button.
- **What Appears:**
  1. Planning spinner activates.
  2. Plan cards render sequentially: Step 1 (`web_search`), Step 2 (`db_create_task`), Step 3 (`generate_schedule`).
  3. Green verified badges `[✔ VERIFIED]` appear on each card as the deterministic verifier checks outputs.
  4. Final status updates to `[COMPLETED]`.
- **Capture Focus:** The real-time step cards updating and the verified status tags.
- **Narration:** Explain the Pydantic plan decomposition, Tavily search, SQLite persistence, and schedule optimization.
- **Recovery Action:** If live Tavily API latency is high, use local offline mock mode (`LLM_PROVIDER=mock`) which executes deterministically in under 3 seconds with identical UI steps.

---

### Scene 4: Scenario 2 — SQLite Task Persistence
- **Time:** 1:15 – 1:35 (20 seconds)
- **Screen to Open:** Tab 2 (`📌 SQLite Task Board`).
- **Action to Perform:** Click Tab 2.
- **Exact Text to Enter:** None.
- **UI Element to Click:** Tab 2 header: `📌 SQLite Task Board`.
- **What Appears:** The tasks table rendered in Streamlit showing Task ID, Title (`A Structured 7-Day Learning Plan For A Beginner. (Python)`), Priority (`HIGH`), Status (`PENDING`), and Due Date.
- **Capture Focus:** Task card badges, priority indicators, and persistent SQLite proof.
- **Narration:** Emphasize that actions are committed to SQLite using parameterized queries, not temporary frontend states.
- **Recovery Action:** If table takes a second to render, ensure Streamlit page zoom is 110% so all columns are visible without horizontal scrolling.

---

### Scene 5: Scenario 3 — Human-in-the-Loop Safety Gate
- **Time:** 1:35 – 2:05 (30 seconds)
- **Screen to Open:** Tab 1 (`⚡ Agent Workspace`).
- **Action to Perform:** Submit task deletion goal.
- **Exact Text to Enter:**  
  `Review my tasks and delete task #1 after asking for my approval.`
- **UI Element to Click:** `[🚀 Run Autonomous Agent]`, then pause at the amber modal, then click `[Approve & Proceed]`.
- **What Appears:**
  1. Step 1 (`db_list_tasks`) completes and is verified.
  2. Engine halts before Step 2. Status changes to `WAITING FOR APPROVAL`.
  3. Amber card renders: `🛑 Action: db_delete_task | Target: Task #1`.
  4. User clicks `[Approve & Proceed]`.
  5. Step 2 executes; verifier confirms deletion in SQLite; status becomes `COMPLETED`.
- **Capture Focus:** The amber approval dialog and the immediate transition after explicit approval.
- **Narration:** Explain fail-closed authorization: no destructive action executes without human confirmation.
- **Recovery Action:** If the button was double-clicked, the session state retains pending approval safely. Click once firmly.

---

### Scene 6: Observability & Closing
- **Time:** 2:05 – 2:30 (25 seconds)
- **Screen to Open:** Tab 3 (`📜 Execution Audit Trace`), then final closing title card.
- **Action to Perform:** Click Tab 3 to display execution log table, then transition to closing title slide.
- **Exact Text to Enter:** None.
- **UI Element to Click:** Tab 3 header: `📜 Execution Audit Trace`.
- **What Appears:** Full execution log showing Step IDs, tool names, inputs, outputs, verification statuses, attempt numbers, and timestamps.
- **Capture Focus:** The complete audit trail table, then the closing slide: `Don't just ask AI what to do. Let it plan, act, verify, and keep you in control.`
- **Narration:** Emphasize full observability, self-healing retries, and the final memorable closing line.
- **Recovery Action:** Cut cleanly to the closing slide in editing.
