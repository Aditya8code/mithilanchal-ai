-- ========================================================
-- MITHILANCHAL AI — Database Schema
-- SQLite schema for tasks, agent plans, and execution logs
-- ========================================================

-- 1. Tasks Table: Stores user tasks and agent-created actionable items
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    priority TEXT DEFAULT 'medium' CHECK(priority IN ('low', 'medium', 'high', 'urgent')),
    status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'in_progress', 'completed', 'cancelled')),
    due_date TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 2. Agent Plans Table: Stores multi-step execution plans created by the planner
CREATE TABLE IF NOT EXISTS agent_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    goal TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    status TEXT DEFAULT 'in_progress' CHECK(status IN ('pending', 'in_progress', 'completed', 'failed', 'cancelled')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 3. Execution Logs Table: Full audit trail of each tool call, inputs, outputs, and statuses
CREATE TABLE IF NOT EXISTS execution_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER,
    task_id INTEGER,
    step_description TEXT,
    tool_name TEXT NOT NULL,
    input_json TEXT,
    output_json TEXT,
    status TEXT NOT NULL,
    attempt INTEGER DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY(plan_id) REFERENCES agent_plans(id) ON DELETE SET NULL,
    FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE SET NULL
);

-- Indexes for efficient queries
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_priority ON tasks(priority);
CREATE INDEX IF NOT EXISTS idx_logs_plan_id ON execution_logs(plan_id);
CREATE INDEX IF NOT EXISTS idx_logs_task_id ON execution_logs(task_id);
