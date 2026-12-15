# 04 — System Design / ERD

Database: SQLite (`database/opsmind.db`), 10 tables, foreign keys enforced (`PRAGMA foreign_keys = ON`).

![ERD](erd.png)

Source: `erd.mmd`

## 1. Relationships
| Relationship | Cardinality | Meaning |
|---|---|---|
| Employees — Employee_Skills — Skills | many-to-many | An employee has many skills with a level; a skill belongs to many employees. |
| Projects — Tasks | 1 : N | A project contains many tasks. |
| Employees — Tasks (`assigned_to`) | 1 : N (optional) | A task has at most one assignee; `NULL` until a recommendation is approved. |
| Tasks — Task_Skills — Skills | many-to-many | Each task requires skills with a minimum level. |
| Tasks — Task_Dependencies — Tasks | many-to-many (self) | A task depends on prerequisite tasks. |
| Tasks — Progress_History | 1 : N | Each progress update is logged. |
| Tasks — Agent_Recommendations | 1 : N | A task can have many AI recommendations over time. |
| Agent_Recommendations — Approval_Logs | 1 : 0..1 | A recommendation has at most one manager decision. |

## 2. Data Dictionary

### Employees
| Column | Type | Constraints / Notes |
|---|---|---|
| id | INTEGER | PK |
| name | TEXT | NOT NULL |
| role | TEXT | NOT NULL (e.g., Backend Developer) |
| max_capacity_hours | REAL | DEFAULT 40.0, > 0 |
| current_workload_hours | REAL | DEFAULT 0.0, >= 0 |
| status | TEXT | DEFAULT 'Active'; Active / On Leave / Inactive |

### Skills
| Column | Type | Constraints / Notes |
|---|---|---|
| id | INTEGER | PK |
| name | TEXT | UNIQUE, NOT NULL |
| category | TEXT | e.g., Backend, Database, AI |

### Employee_Skills
| Column | Type | Constraints / Notes |
|---|---|---|
| employee_id | INTEGER | PK part, FK → Employees.id |
| skill_id | INTEGER | PK part, FK → Skills.id |
| proficiency_level | INTEGER | NOT NULL, 1 (Beginner) – 5 (Expert) |

### Projects
| Column | Type | Constraints / Notes |
|---|---|---|
| id | INTEGER | PK |
| name | TEXT | NOT NULL |
| description | TEXT | |
| start_date / end_date | TEXT | NOT NULL, `YYYY-MM-DD` |
| status | TEXT | DEFAULT 'Active'; Active / Completed / On Hold |

### Tasks
| Column | Type | Constraints / Notes |
|---|---|---|
| id | INTEGER | PK |
| project_id | INTEGER | FK → Projects.id |
| assigned_to | INTEGER | FK → Employees.id, nullable |
| title | TEXT | NOT NULL |
| description | TEXT | |
| priority | TEXT | DEFAULT 'Medium'; Low / Medium / High / Critical |
| estimated_hours | REAL | NOT NULL, > 0 |
| start_date | TEXT | `YYYY-MM-DD` |
| deadline | TEXT | NOT NULL, `YYYY-MM-DD` |
| progress_percent | REAL | DEFAULT 0.0, 0–100 |
| status | TEXT | DEFAULT 'Pending'; Pending / In Progress / Delayed / Blocked / Completed |

### Task_Skills
| Column | Type | Constraints / Notes |
|---|---|---|
| task_id | INTEGER | PK part, FK → Tasks.id |
| skill_id | INTEGER | PK part, FK → Skills.id |
| required_level | INTEGER | DEFAULT 3, 1–5 |

### Task_Dependencies
| Column | Type | Constraints / Notes |
|---|---|---|
| id | INTEGER | PK |
| task_id | INTEGER | FK → Tasks.id (dependent task) |
| depends_on_task_id | INTEGER | FK → Tasks.id (prerequisite); `task_id != depends_on_task_id` |

### Progress_History
| Column | Type | Constraints / Notes |
|---|---|---|
| id | INTEGER | PK |
| task_id | INTEGER | FK → Tasks.id |
| progress_percent | REAL | NOT NULL, 0–100 (actual) |
| expected_percent | REAL | 0–100 (expected at that time) |
| blocker_note | TEXT | Optional reason for delay |
| recorded_at | TEXT | DEFAULT datetime('now') |

### Agent_Recommendations
| Column | Type | Constraints / Notes |
|---|---|---|
| id | INTEGER | PK |
| agent_name | TEXT | NOT NULL; 'Operations Agent' or 'Problem-Solving Agent' |
| task_id | INTEGER | FK → Tasks.id |
| recommendation_type | TEXT | NOT NULL: ASSIGN_TASK, REASSIGN, SPLIT_TASK, EXTEND_DEADLINE, … |
| diagnosis_summary | TEXT | Root-cause summary (Problem-Solving Agent) |
| proposed_action_json | TEXT | NOT NULL; executable payload (see SRS BR-09) |
| reasoning | TEXT | NOT NULL; shown to the manager |
| confidence_score | REAL | 0.0 – 1.0 |
| status | TEXT | DEFAULT 'PENDING'; PENDING / APPROVED / REJECTED |
| created_at | TEXT | DEFAULT datetime('now') |

### Approval_Logs
| Column | Type | Constraints / Notes |
|---|---|---|
| id | INTEGER | PK |
| recommendation_id | INTEGER | UNIQUE, FK → Agent_Recommendations.id |
| decision | TEXT | NOT NULL; APPROVED / REJECTED |
| manager_note | TEXT | Optional |
| decided_at | TEXT | DEFAULT datetime('now') |

## 3. Design Notes
- **Workload** is stored in hours; percentage is derived (`current_workload_hours / max_capacity_hours`).
- **Consistency:** `assign_task_to_employee` and `record_manager_decision` run in transactions so workload, status and logs stay synchronized.
- **Action_Logs:** mentioned in the workflow document but not part of the 10 implemented tables. See README "Known gaps".
