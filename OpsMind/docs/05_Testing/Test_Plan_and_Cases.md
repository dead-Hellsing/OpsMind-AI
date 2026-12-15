# 05 — Testing

## 1. Test Plan

### 1.1 Objectives
Verify that OpsMind AI meets the SRS: correct data handling, correct deterministic calculations, safe and useful agent recommendations, and a manager-approval flow that never changes data without approval.

### 1.2 Test levels
| Level | Target | Method |
|---|---|---|
| Unit | `queries.py` functions, scoring, expected progress, risk calculation | pytest on a freshly seeded database |
| Integration | services ↔ database, agents ↔ database, approval → execution | pytest / scripts |
| Agent | Operations Agent and Problem-Solving Agent outputs | seeded scenarios; Gemini mocked for repeatability, plus a few live runs |
| System / UI | Browser workflows end to end | manual test sessions |
| Non-functional | Performance, failure handling (Gemini down), data integrity | manual + scripts |

### 1.3 Test environment and data
- Reset before every run: `python database/seed.py`.
- Baseline data (from the seed):

| Entity | State |
|---|---|
| Ahmed (#1) | Python 5, SQL 4 · 20/40 h (50%) |
| Omar (#2) | Python 5, SQL 5, Docker 4 · 36/40 h (90%) |
| Ali (#3) | Java 4, SQL 3 · 12/40 h (30%) |
| Sara (#4) | Python 4, LangGraph 5 · 24/40 h (60%) |
| Mona (#5) | On Leave |
| Task #1 Database Migration | Omar · Delayed · 30% vs 75% expected |
| Task #2 Build User Profile API | Ahmed · Blocked · depends on Task #1 |
| Task #3 Build Login API | Unassigned · Pending · Python 4, SQL 4 · 10 h |
| Task #4 AI Intent Classifier | Sara · In Progress · 50% vs 48% expected |
| Recommendation #1 | Problem-Solving Agent on Task #1 · PENDING |

### 1.4 Entry / exit criteria
- **Entry:** schema and seed run without errors; services and agents implemented for the feature under test.
- **Exit:** all High-priority cases pass; no open defect that changes data without approval or produces wrong calculations.

### 1.5 Risks
LLM non-determinism (mitigated by Python calculations and output validation), API quota/latency, date-dependent tests (use fixed "today" in tests).

## 2. Test Cases
Status column: **Not run** — to be filled during execution.

### 2.1 Database and data access
| ID | Description | Steps | Expected result | Req. | Priority | Status |
|---|---|---|---|---|---|---|
| TC-DB-01 | Schema creation | Run `python database/db.py` | 10 tables created and listed | NFR-04 | High | Not run |
| TC-DB-02 | Seed reset | Run `python database/seed.py` twice | Same data both times; ids restart | NFR-08 | High | Not run |
| TC-DB-03 | Foreign keys enforced | Insert a task with a non-existing `project_id` | Insert rejected | NFR-04 | High | Not run |
| TC-DB-04 | CHECK constraints | Insert employee with capacity 0; skill level 6; progress 120 | Each insert rejected | NFR-04 | High | Not run |
| TC-DB-05 | Self-dependency | Insert dependency with `task_id = depends_on_task_id` | Rejected | FR-11 | Medium | Not run |
| TC-DB-06 | Available employees | Call `get_available_employees_with_skills()` | Returns Ahmed, Omar, Ali, Sara with `available_hours`, `workload_percent`, skills; Mona excluded | FR-16 | High | Not run |
| TC-DB-07 | Unassigned tasks | Call `get_unassigned_tasks()` | Only Task #3, with required skills Python 4, SQL 4 | FR-15 | High | Not run |
| TC-DB-08 | Monitoring tasks | Call `get_active_tasks_for_monitoring()` | Tasks #1, #2, #4 with project and employee names | FR-21 | High | Not run |
| TC-DB-09 | Full context | Call `get_task_full_context(1)` / `(999)` | Context for #1 with employee, history, dependencies; `None` for 999 | FR-26 | High | Not run |
| TC-DB-10 | Assign task | `assign_task_to_employee(3, 1)` | Task #3 assigned to Ahmed, status In Progress, Ahmed's workload +10 h | BR-07 | High | Not run |
| TC-DB-11 | Log progress | `log_task_progress(4, 60, 55, "note")` | Task progress 60; history row created | FR-13 | High | Not run |
| TC-DB-12 | Auto-complete | `log_task_progress(4, 100)` | Status Completed | FR-14 | High | Not run |
| TC-DB-13 | Save recommendation | `save_agent_recommendation(...)` | Row with status PENDING; JSON payload stored; id returned | FR-19 | High | Not run |
| TC-DB-14 | Pending list | `get_pending_recommendations()` | Newest first; `proposed_action` parsed into dict | FR-33 | High | Not run |
| TC-DB-15 | Manager decision atomic | `record_manager_decision(1, "APPROVED", "ok")` | Status updated and `Approval_Logs` row created together | FR-35 | High | Not run |
| TC-DB-16 | Double decision | Call `record_manager_decision` twice for the same id | Second call fails; one log row only | FR-35 | High | Not run |

### 2.2 Operations Agent — Planning
| ID | Description | Input | Expected result | Req. | Priority | Status |
|---|---|---|---|---|---|---|
| TC-OP-01 | Best candidate | Task #3 | Ahmed recommended (only fully qualified employee with enough free hours); recommendation PENDING, type ASSIGN_TASK | FR-18/19 | High | Not run |
| TC-OP-02 | Skill match calculation | Ahmed vs Task #3 | skill_match = 100% | BR-01 | High | Not run |
| TC-OP-03 | Missing skill excluded | Ali (no Python), Sara (no SQL) | Excluded from candidates | BR-02 | High | Not run |
| TC-OP-04 | Insufficient capacity excluded | Omar has 4 h free, task needs 10 h | Excluded | BR-02 | High | Not run |
| TC-OP-05 | On Leave excluded | Mona | Never a candidate | FR-17 | High | Not run |
| TC-OP-06 | No eligible employee | Set Ahmed to On Leave, then request | "No suitable employee" with reasons; nothing forced | FR-20 | High | Not run |
| TC-OP-07 | Balance skill vs workload | Two qualified employees: high skill/high load vs slightly lower skill/low load | Ranking follows the score formula and is reproducible | BR-03 | Medium | Not run |
| TC-OP-08 | Explanation present | Run with Gemini | Reasoning mentions real data (skills, workload) only | NFR-02 | Medium | Not run |
| TC-OP-09 | Gemini failure | Disable API key | Ranking still produced; message shown; no crash | NFR-09 | High | Not run |

### 2.3 Operations Agent — Monitoring
| ID | Description | Input | Expected result | Req. | Priority | Status |
|---|---|---|---|---|---|---|
| TC-MN-01 | Expected progress | Task with start/deadline and a fixed "today" | Matches BR-04 formula | FR-21 | High | Not run |
| TC-MN-02 | High risk | Task #1 (30% vs 75%) | Risk = High; sent to Problem-Solving Agent | FR-22/25 | High | Not run |
| TC-MN-03 | Blocked task | Task #2 | Risk = High; status Blocked | FR-23 | High | Not run |
| TC-MN-04 | Low risk | Task #4 (50% vs 48%) | Risk = Low; not escalated | FR-22 | High | Not run |
| TC-MN-05 | Medium risk | Task with gap 20 | Risk = Medium; escalated | BR-05 | Medium | Not run |
| TC-MN-06 | Overdue task | Deadline passed, progress < 100 | Risk = High | BR-05 | Medium | Not run |
| TC-MN-07 | Status update | Run monitoring on a lagging In Progress task | Status becomes Delayed | FR-24 | High | Not run |
| TC-MN-08 | Dependency resolved | Complete Task #1, re-run monitoring | Task #2 no longer Blocked | BR-06 | Medium | Not run |

### 2.4 Problem-Solving Agent
| ID | Description | Input | Expected result | Req. | Priority | Status |
|---|---|---|---|---|---|---|
| TC-PS-01 | Overload diagnosis | Task #1 | Cause includes Employee Overload with evidence (Omar 90%, blocker note) and confidence | FR-27/28 | High | Not run |
| TC-PS-02 | Blocked dependency diagnosis | Task #2 | Cause includes Blocked Dependency citing Task #1 | FR-27 | High | Not run |
| TC-PS-03 | Uncertain cause | Task with no history/blockers and normal workload | "Cause uncertain"; no invented cause | FR-29 | High | Not run |
| TC-PS-04 | Valid reassignment | Task #1 | Proposed new assignee has required skills and enough free hours | FR-31 | High | Not run |
| TC-PS-05 | Invalid solution rejected | Force a proposal to an employee without the skill | Validation fails; next option proposed | FR-31 | High | Not run |
| TC-PS-06 | Recommendation stored | After run | PENDING row with diagnosis summary, JSON payload, reasoning, confidence | FR-32 | High | Not run |
| TC-PS-07 | Invalid LLM output | Mock malformed JSON | Retry once, then fail safely without saving | NFR-02 | High | Not run |
| TC-PS-08 | Task not found | `task_id = 999` | Clear message; no crash | UC-07 E1 | Medium | Not run |

### 2.5 Approval and execution
| ID | Description | Steps | Expected result | Req. | Priority | Status |
|---|---|---|---|---|---|---|
| TC-AP-01 | Approve assignment | Approve ASSIGN recommendation for Task #3 | Decision logged; Task #3 assigned; workload updated | FR-35/36 | High | Not run |
| TC-AP-02 | Reject | Reject Recommendation #1 | Status REJECTED; log row; task and employees unchanged | FR-37 | High | Not run |
| TC-AP-03 | No execution without approval | Leave a recommendation PENDING | Data unchanged | NFR-03 | High | Not run |
| TC-AP-04 | Stale approval | Employee loses capacity before approval | Execution refused with message | UC-08 E2 | High | Not run |
| TC-AP-05 | Approve reassignment | Approve REASSIGN for Task #1 | Task reassigned; hours moved from Omar to new assignee | BR-07 | High | Not run |
| TC-AP-06 | Approve deadline extension | Approve EXTEND_DEADLINE | Task deadline updated | FR-36 | Medium | Not run |
| TC-AP-07 | Dashboard refresh | After a decision | UI shows new state without manual reload | FR-41 | Medium | Not run |

### 2.6 Web UI / functional
| ID | Description | Expected result | Req. | Priority | Status |
|---|---|---|---|---|---|
| TC-UI-01 | Add employee with skills | Appears in list with workload 0% | FR-01/02 | High | Not run |
| TC-UI-02 | Invalid employee input | Error message; nothing saved | NFR-06 | Medium | Not run |
| TC-UI-03 | Create project with end < start | Rejected | FR-08 | Medium | Not run |
| TC-UI-04 | Create task with skills and dependency | Saved as Pending, unassigned | FR-09–12 | High | Not run |
| TC-UI-05 | Circular dependency | Rejected | FR-11 | Medium | Not run |
| TC-UI-06 | Update progress | Task and history updated | FR-13 | High | Not run |
| TC-UI-07 | Dashboard numbers | Counts match the database | FR-39 | High | Not run |
| TC-UI-08 | Arabic text | Arabic descriptions display correctly | NFR-11 | Low | Not run |

### 2.7 Non-functional
| ID | Description | Expected result | Req. | Priority | Status |
|---|---|---|---|---|---|
| TC-NF-01 | Page load with 50 employees / 500 tasks | < 3 s (no LLM) | NFR-05 | Medium | Not run |
| TC-NF-02 | Recommendation latency | < 30 s typical | NFR-05 | Medium | Not run |
| TC-NF-03 | Repeatability | Same input → same score/risk on repeated runs | NFR-01 | High | Not run |
| TC-NF-04 | Secrets | API key not in repository / logs | NFR-10 | High | Not run |
| TC-NF-05 | Audit trail | Every decision has a log row with timestamp | NFR-12 | High | Not run |

## 3. Traceability Summary
| Area | Test cases |
|---|---|
| Employee / project / task management | TC-DB-03–05, TC-UI-01–06 |
| Planning | TC-OP-01–09 |
| Monitoring | TC-MN-01–08 |
| Diagnosis & decision | TC-PS-01–08 |
| Approval & execution | TC-AP-01–07, TC-DB-15–16 |
| Dashboard | TC-UI-07 |
| Non-functional | TC-NF-01–05 |

## 4. Test Execution Report (template)
| Run date | Tester | Build / commit | Total | Passed | Failed | Blocked | Notes |
|---|---|---|---|---|---|---|---|
| [TO COMPLETE] | | | | | | | |

### Defect log (template)
| Defect ID | Related test | Description | Severity | Status |
|---|---|---|---|---|
| [TO COMPLETE] | | | | |
