# 02 — Software Requirements Specification (SRS)

**System:** OpsMind AI  **Version:** 1.0 (draft)  **Date:** 2026-11-22

## 1. Introduction
### 1.1 Purpose
This document specifies the functional and non-functional requirements of OpsMind AI, a system that helps a manager plan, monitor and fix problems in company operations with the support of two AI agents.

### 1.2 Scope
OpsMind AI manages employees, skills, projects and tasks; recommends task assignments; detects delay risk; diagnoses delay causes; and proposes solutions that require manager approval. See *01_Project_Overview* for in/out of scope.

### 1.3 Definitions
| Term | Meaning |
|---|---|
| Workload % | `current_workload_hours / max_capacity_hours × 100` |
| Available hours | `max_capacity_hours − current_workload_hours` |
| Skill match | How well an employee's skill levels cover a task's required skills (0–100%) |
| Expected progress | Percentage of the task that should be complete today, based on elapsed time |
| Progress gap | `expected_percent − actual progress_percent` |
| Recommendation | A stored AI proposal (`Agent_Recommendations`) with status PENDING / APPROVED / REJECTED |
| HITL | Human-in-the-loop (manager approval) |

### 1.4 References
- Project idea and revised workflow documents.
- `database/README.md` (schema, queries, seeded scenarios).

## 2. Overall Description
### 2.1 Product perspective
Layered web application: Browser UI → FastAPI → Python services → SQLite; AI layer (LangGraph + Gemini) reads and writes through the data access layer.

### 2.2 User classes
| User | Description |
|---|---|
| Manager | Only human actor. Enters data, creates tasks, reviews and approves/rejects recommendations. |

### 2.3 Operating environment
Python 3.10+, an OS able to run the Python server and a modern browser; internet access for the Gemini API; local SQLite file.

### 2.4 Constraints
- LLM provider is Gemini API.
- All database access goes through `db.py` / `queries.py`.
- Foreign keys are enforced (`PRAGMA foreign_keys = ON`).
- Calculations (scores, risk) are done in Python, not by the LLM.

### 2.5 Assumptions and dependencies
- A single manager uses the system; no login.
- Progress is updated manually (by the manager) through the UI.
- Gemini API key is available and quota is sufficient.
- Dates are ISO `YYYY-MM-DD`.

## 3. Functional Requirements

### 3.1 Employee and Skill Management
| ID | Requirement | Priority |
|---|---|---|
| FR-01 | The system shall let the manager add an employee with name, role, maximum weekly capacity (hours) and status (Active / On Leave / Inactive). | High |
| FR-02 | The system shall let the manager assign skills to an employee with a proficiency level from 1 to 5. | High |
| FR-03 | The system shall maintain a standardized list of skills (unique name, optional category). | High |
| FR-04 | The system shall show each employee's current workload (hours and %) and assigned tasks. | Medium |
| FR-05 | The system shall allow editing employee data and status. | Medium |

### 3.2 Project Management
| ID | Requirement | Priority |
|---|---|---|
| FR-06 | The system shall let the manager create a project with name, description, start date, end date and status (Active / Completed / On Hold). | High |
| FR-07 | The system shall list a project's tasks and its overall completion percentage. | High |
| FR-08 | The system shall reject a project whose end date is before its start date. | Medium |

### 3.3 Task Management
| ID | Requirement | Priority |
|---|---|---|
| FR-09 | The system shall let the manager create a task with project, title, description, priority (Low/Medium/High/Critical), estimated hours, start date and deadline. | High |
| FR-10 | The system shall let the manager specify required skills for a task with a minimum level (1–5, default 3). | High |
| FR-11 | The system shall let the manager define dependencies between tasks (a task depends on another task) and shall reject self-dependency and circular dependencies. | High |
| FR-12 | A newly created task shall have `assigned_to = NULL` and status `Pending`. | High |
| FR-13 | The system shall let the manager update task progress (0–100) with an optional blocker note; each update is saved to `Progress_History`. | High |
| FR-14 | When progress reaches 100%, the task status shall become `Completed`. | High |

### 3.4 Operations Agent — Planning
| ID | Requirement | Priority |
|---|---|---|
| FR-15 | The system shall let the manager request an assignment recommendation for each unassigned `Pending` task. | High |
| FR-16 | The backend shall compute, for each `Active` employee, the skill match and available capacity (Python algorithm). | High |
| FR-17 | The backend shall exclude employees that are not `Active`, lack a required skill, or do not have enough available hours for the task. | High |
| FR-18 | The backend shall rank remaining candidates by a score combining skill match and available capacity **[Proposed: see §5]**. | High |
| FR-19 | The agent shall produce a recommendation (type `ASSIGN_TASK`) containing suggested employee, score, and a human-readable reason, stored as `PENDING`. | High |
| FR-20 | If no employee qualifies, the agent shall report that clearly (no forced assignment) and state why. | High |

### 3.5 Operations Agent — Monitoring
| ID | Requirement | Priority |
|---|---|---|
| FR-21 | The system shall compute expected progress for each active task from start date, deadline and today's date. | High |
| FR-22 | The system shall compare expected and actual progress and assign a risk level (Low / Medium / High) **[Proposed thresholds: see §5]**. | High |
| FR-23 | The system shall treat dependencies that are not completed as a risk factor and shall mark tasks as `Blocked` when appropriate. | Medium |
| FR-24 | The system shall update task status to `Delayed` / `Blocked` when monitoring detects it. | High |
| FR-25 | The system shall send medium/high-risk tasks, with evidence, to the Problem-Solving Agent. | High |

### 3.6 Problem-Solving Agent — Diagnosis and Decision
| ID | Requirement | Priority |
|---|---|---|
| FR-26 | The agent shall receive the full task context: task, assignee, required skills, workload, progress history, dependencies, and blocker notes (`get_task_full_context`). | High |
| FR-27 | The agent shall identify possible causes from the set: Employee Overload, Blocked Dependency, Skill Mismatch, Unrealistic Deadline, Missing Information. | High |
| FR-28 | Each cause shall include supporting evidence from the data and a confidence value (0.0–1.0). | High |
| FR-29 | If evidence is insufficient, the agent shall state that the cause is uncertain instead of inventing one. | High |
| FR-30 | The agent shall propose one or more solutions: `REASSIGN`, `SPLIT_TASK`, `EXTEND_DEADLINE`, change priority, add supporting employee. | High |
| FR-31 | Before proposing, the system shall validate the solution against skills, workload and dependencies (e.g., the new assignee has required skills and free capacity). | High |
| FR-32 | The recommendation shall include diagnosis summary, executable action payload (JSON), reasoning, expected impact and confidence score, stored as `PENDING`. | High |

### 3.7 Manager Approval and Execution
| ID | Requirement | Priority |
|---|---|---|
| FR-33 | The system shall list all `PENDING` recommendations, newest first, with reasoning and evidence. | High |
| FR-34 | The manager shall be able to approve or reject each recommendation with an optional note. | High |
| FR-35 | The decision shall be saved atomically: recommendation status updated and an `Approval_Logs` record created (one decision per recommendation). | High |
| FR-36 | Only after approval, the backend shall validate the action and execute it (e.g., assign task, update workload, change deadline). | High |
| FR-37 | A rejected recommendation shall not change task or employee data. | High |
| FR-38 | Executed actions shall be traceable (see known gap on `Action_Logs` in README). | Medium |

### 3.8 Dashboard and Reports
| ID | Requirement | Priority |
|---|---|---|
| FR-39 | The dashboard shall show: number of projects, tasks, employees; completed and delayed tasks; project completion percentage; high-risk tasks. | High |
| FR-40 | The system shall provide reports on project status, risks, delay causes and recommended solutions. | Medium |
| FR-41 | The UI shall refresh after a decision is executed to show the new task state. | High |

## 4. Non-Functional Requirements
| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Correctness | Scores, workload, expected progress and risk levels shall be calculated by deterministic Python code and be reproducible for the same input. |
| NFR-02 | Reliability of AI | The LLM shall receive only data from the database; its output shall be validated (e.g., required JSON fields, valid employee/task IDs) before storing. Invalid output shall be rejected or retried. |
| NFR-03 | Safety | No data-changing action shall run without an `APPROVED` decision. |
| NFR-04 | Data integrity | Foreign keys, CHECK constraints and transactions shall protect consistency (e.g., workload stays synchronized with assignments). |
| NFR-05 | Performance | Pages load in under 3 seconds for up to 50 employees and 500 tasks (excluding LLM calls). An agent recommendation should return within 30 seconds under normal Gemini API conditions. |
| NFR-06 | Usability | Forms validate input and show clear error messages; recommendations are displayed in plain language. |
| NFR-07 | Maintainability | Code is split into `database/`, `services/`, `agent/`, `frontend/`; no raw SQL outside `database/`. |
| NFR-08 | Testability | A seed script resets the database to a known state for tests and demos. |
| NFR-09 | Availability / failure | If Gemini API fails, the system shall continue to work (manual management and deterministic risk calculation) and show a clear message. |
| NFR-10 | Security | API keys are read from environment variables / `.env` and never committed. |
| NFR-11 | Localization | Data fields may contain Arabic text (UTF-8); UI language to be decided by the team. |
| NFR-12 | Auditability | Every recommendation and manager decision is permanently stored with timestamps. |

## 5. Business Rules and Algorithms (Proposed)
> These formulas follow the project idea ("balance skill and available capacity") but the exact numbers are **[Proposed]** and should be confirmed by the team.

**BR-01 Skill match** (per employee, per task):
for each required skill *s* with required level *r_s* and employee level *e_s* (0 if missing):
`coverage_s = min(e_s / r_s, 1)`;  `skill_match = average(coverage_s) × 100`.

**BR-02 Eligibility (hard filters):** employee status = `Active`; `skill_match` covers every required skill (each `e_s ≥ r_s`); `available_hours ≥ estimated_hours`.

**BR-03 Assignment score:**
`score = 0.6 × skill_match + 0.4 × availability`, where `availability = available_hours / max_capacity_hours × 100`. Highest score wins; ties are broken by lower workload.

**BR-04 Expected progress:**
`expected = clamp((today − start_date) / (deadline − start_date), 0, 1) × 100`.

**BR-05 Risk level:** `gap = expected − progress_percent`.
| Condition | Risk |
|---|---|
| status = Blocked, or gap > 30, or deadline passed and progress < 100 | High |
| 15 < gap ≤ 30 | Medium |
| gap ≤ 15 | Low |

**BR-06 Dependency rule:** a task cannot be `In Progress` normally while a prerequisite task is not `Completed`; such tasks are marked `Blocked`.

**BR-07 Workload sync:** assigning a task adds its `estimated_hours` to the employee's `current_workload_hours`; reassignment moves the hours from the old to the new employee.

**BR-08 Status values** (enforced by CHECK constraints):
Employee: Active / On Leave / Inactive · Project: Active / Completed / On Hold · Task: Pending / In Progress / Delayed / Blocked / Completed · Priority: Low / Medium / High / Critical · Recommendation: PENDING / APPROVED / REJECTED.

**BR-09 Standard action payloads** (`proposed_action_json`):
- `{"action": "ASSIGN", "employee_id": <int>}`
- `{"action": "REASSIGN", "from_employee_id": <int>, "to_employee_id": <int>}`
- `{"action": "EXTEND_DEADLINE", "new_deadline": "YYYY-MM-DD"}`
- `{"action": "SPLIT_TASK", "subtasks": [...]}`

## 6. External Interface Requirements
### 6.1 Web interface
`dashboard`, `employees`, `projects`, `tasks`, `ai_operations` (recommendations, approve/reject buttons).

### 6.2 Software interfaces
| Interface | Description |
|---|---|
| SQLite | via `database/db.py` and `database/queries.py` |
| Gemini API | HTTPS; used by the agents for reasoning and explanation |
| LangGraph | Orchestrates agent nodes, conditional routing and the approval interrupt |

### 6.3 Data access functions (existing)
`get_available_employees_with_skills`, `get_unassigned_tasks`, `get_active_tasks_for_monitoring`, `get_task_full_context`, `save_agent_recommendation`, `get_pending_recommendations`, `record_manager_decision`, `assign_task_to_employee`, `log_task_progress`.

## 7. Traceability (Requirements → Use Cases)
| Use case | Requirements |
|---|---|
| UC-01 Manage Employees & Skills | FR-01–05 |
| UC-02 Manage Projects | FR-06–08 |
| UC-03 Manage Tasks | FR-09–12 |
| UC-04 Update Task Progress | FR-13–14 |
| UC-05 Get Assignment Recommendation | FR-15–20 |
| UC-06 Monitor Progress & Risk | FR-21–25 |
| UC-07 Diagnose Problem & Recommend Solution | FR-26–32 |
| UC-08 Review Recommendation (Approve/Reject) | FR-33–38 |
| UC-09 View Dashboard & Reports | FR-39–41 |
