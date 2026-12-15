PRAGMA foreign_keys = ON;

-- 1. جدول الموظفين
CREATE TABLE IF NOT EXISTS Employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    max_capacity_hours REAL NOT NULL DEFAULT 40.0 CHECK (max_capacity_hours > 0),
    current_workload_hours REAL NOT NULL DEFAULT 0.0 CHECK (current_workload_hours >= 0),
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'On Leave', 'Inactive'))
);

-- 2. جدول المهارات
CREATE TABLE IF NOT EXISTS Skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    category TEXT
);

-- جدول ربط مهارات الموظفين (Many-to-Many)
CREATE TABLE IF NOT EXISTS Employee_Skills (
    employee_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    proficiency_level INTEGER NOT NULL CHECK (proficiency_level BETWEEN 1 AND 5),
    PRIMARY KEY (employee_id, skill_id),
    FOREIGN KEY (employee_id) REFERENCES Employees(id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES Skills(id) ON DELETE CASCADE
);

-- 3. جدول المشاريع
CREATE TABLE IF NOT EXISTS Projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Completed', 'On Hold'))
);

-- 4. جدول المهام
CREATE TABLE IF NOT EXISTS Tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    assigned_to INTEGER, -- بيكون NULL لحد ما الـ Agent يرشح موظف والمدير يوافق
    title TEXT NOT NULL,
    description TEXT,
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High', 'Critical')),
    estimated_hours REAL NOT NULL CHECK (estimated_hours > 0),
    start_date TEXT,
    deadline TEXT NOT NULL,
    progress_percent REAL NOT NULL DEFAULT 0.0 CHECK (progress_percent BETWEEN 0 AND 100),
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'In Progress', 'Delayed', 'Blocked', 'Completed')),
    FOREIGN KEY (project_id) REFERENCES Projects(id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_to) REFERENCES Employees(id) ON DELETE SET NULL
);

-- جدول ربط المهارات المطلوبة لكل مهمة
CREATE TABLE IF NOT EXISTS Task_Skills (
    task_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    required_level INTEGER NOT NULL DEFAULT 3 CHECK (required_level BETWEEN 1 AND 5),
    PRIMARY KEY (task_id, skill_id),
    FOREIGN KEY (task_id) REFERENCES Tasks(id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES Skills(id) ON DELETE CASCADE
);

-- 5. جدول اعتماديات المهام (Task Dependencies)
CREATE TABLE IF NOT EXISTS Task_Dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    depends_on_task_id INTEGER NOT NULL,
    UNIQUE(task_id, depends_on_task_id),
    CHECK (task_id != depends_on_task_id),
    FOREIGN KEY (task_id) REFERENCES Tasks(id) ON DELETE CASCADE,
    FOREIGN KEY (depends_on_task_id) REFERENCES Tasks(id) ON DELETE CASCADE
);

-- 6. جدول سجل التقدم (Progress History)
CREATE TABLE IF NOT EXISTS Progress_History (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    progress_percent REAL NOT NULL CHECK (progress_percent BETWEEN 0 AND 100),
    expected_percent REAL CHECK (expected_percent BETWEEN 0 AND 100),
    blocker_note TEXT,
    recorded_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (task_id) REFERENCES Tasks(id) ON DELETE CASCADE
);

-- 7. جدول توصيات الذكاء الاصطناعي (Agent Recommendations)
CREATE TABLE IF NOT EXISTS Agent_Recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_name TEXT NOT NULL CHECK (agent_name IN ('Operations Agent', 'Problem-Solving Agent')),
    task_id INTEGER NOT NULL,
    recommendation_type TEXT NOT NULL, -- e.g., 'ASSIGN_TASK', 'REASSIGN', 'EXTEND_DEADLINE', 'SPLIT_TASK'
    diagnosis_summary TEXT,
    proposed_action_json TEXT NOT NULL, -- JSON جاهز للتنفيذ في الـ Backend
    reasoning TEXT NOT NULL,
    confidence_score REAL CHECK (confidence_score BETWEEN 0 AND 1),
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (task_id) REFERENCES Tasks(id) ON DELETE CASCADE
);

-- 8. جدول سجل موافقات المدير (Approval Logs)
CREATE TABLE IF NOT EXISTS Approval_Logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recommendation_id INTEGER NOT NULL UNIQUE,
    decision TEXT NOT NULL CHECK (decision IN ('APPROVED', 'REJECTED')),
    manager_note TEXT,
    decided_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (recommendation_id) REFERENCES Agent_Recommendations(id) ON DELETE CASCADE
);

-- 9. جدول سجل الإجراءات المنفذة (Action Logs)
CREATE TABLE IF NOT EXISTS Action_Logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recommendation_id INTEGER,
    task_id INTEGER NOT NULL,
    action_type TEXT NOT NULL,
    action_details TEXT NOT NULL,
    executed_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (recommendation_id) REFERENCES Agent_Recommendations(id) ON DELETE SET NULL,
    FOREIGN KEY (task_id) REFERENCES Tasks(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS Task_Subtasks (
    child_id INTEGER PRIMARY KEY REFERENCES Tasks(id) ON DELETE CASCADE,
    parent_id INTEGER NOT NULL REFERENCES Tasks(id) ON DELETE CASCADE,
    CHECK (child_id != parent_id)
);

CREATE TABLE IF NOT EXISTS Task_Effort (
    task_id INTEGER PRIMARY KEY REFERENCES Tasks(id) ON DELETE CASCADE,
    remaining_hours REAL CHECK (remaining_hours >= 0),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS Action_Followups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recommendation_id INTEGER NOT NULL UNIQUE REFERENCES Agent_Recommendations(id) ON DELETE CASCADE,
    task_id INTEGER NOT NULL REFERENCES Tasks(id) ON DELETE CASCADE,
    baseline_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
