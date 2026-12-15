# 03 — Use Cases

## 1. Actors
| Actor | Type | Description |
|---|---|---|
| Manager | Primary (human) | Enters data, requests recommendations, approves or rejects them. |
| Operations Agent | Internal system actor | Planning and monitoring. |
| Problem-Solving Agent | Internal system actor | Diagnosis and decision. |
| Gemini API | External system | LLM used by the agents for reasoning/explanation. |

## 2. Use Case Diagram
![Use Case Diagram](use_case_diagram.png)

Source: `use_case_diagram.mmd`

```mermaid
flowchart LR
    M(["👤 Manager"])

    UC1([UC-01 Manage Employees & Skills])
    UC2([UC-02 Manage Projects])
    UC3([UC-03 Manage Tasks])
    UC4([UC-04 Update Task Progress])
    UC9([UC-09 View Dashboard & Reports])
    UC5([UC-05 Get Assignment Recommendation])
    UC8([UC-08 Review Recommendation])
    UC6([UC-06 Monitor Progress & Risk])
    UC7([UC-07 Diagnose & Recommend Solution])

    OA(["🤖 Operations Agent"])
    PA(["🤖 Problem-Solving Agent"])
    G(["☁️ Gemini API"])

    M --- UC1
    M --- UC2
    M --- UC3
    M --- UC4
    M --- UC9
    M --- UC5
    M --- UC8

    UC5 -. "«include»" .-> UC8
    UC6 -. "«include» risky task" .-> UC7
    UC7 -. "«include»" .-> UC8

    UC5 --- OA
    UC6 --- OA
    UC7 --- PA
    OA --- G
    PA --- G
```

## 3. Use Case Summary
| ID | Name | Primary actor | Requirements |
|---|---|---|---|
| UC-01 | Manage Employees & Skills | Manager | FR-01–05 |
| UC-02 | Manage Projects | Manager | FR-06–08 |
| UC-03 | Manage Tasks | Manager | FR-09–12 |
| UC-04 | Update Task Progress | Manager | FR-13–14 |
| UC-05 | Get Assignment Recommendation | Manager / Operations Agent | FR-15–20 |
| UC-06 | Monitor Progress & Risk | Operations Agent | FR-21–25 |
| UC-07 | Diagnose Problem & Recommend Solution | Problem-Solving Agent | FR-26–32 |
| UC-08 | Review Recommendation (Approve/Reject) | Manager | FR-33–38 |
| UC-09 | View Dashboard & Reports | Manager | FR-39–41 |

---

## 4. Detailed Use Cases

### UC-01 Manage Employees & Skills
| Field | Description |
|---|---|
| Actor | Manager |
| Goal | Maintain employee records, capacity and skill levels. |
| Preconditions | Manager opened the Employees page. |
| Trigger | Manager chooses "Add employee" or edits an existing one. |
| Main flow | 1. Manager enters name, role, max weekly hours, status. 2. Manager selects skills and a level 1–5 for each. 3. System validates input. 4. System saves employee and skills. 5. System shows the updated list with workload. |
| Alternative flows | A1. Skill not in list → manager adds it to the standardized skills list first. A2. Manager changes status to On Leave → employee is excluded from future recommendations. |
| Exceptions | E1. Capacity ≤ 0 or level outside 1–5 → error message, nothing saved. E2. Duplicate skill name → rejected (unique constraint). |
| Postconditions | Employee and skills stored in SQLite. |

### UC-02 Manage Projects
| Field | Description |
|---|---|
| Actor | Manager |
| Goal | Create and maintain projects. |
| Preconditions | None. |
| Main flow | 1. Manager enters name, description, start date, end date, status. 2. System validates dates. 3. System saves the project. 4. Manager can open a project and see its tasks and completion %. |
| Exceptions | E1. End date before start date → error. |
| Postconditions | Project stored. |

### UC-03 Manage Tasks
| Field | Description |
|---|---|
| Actor | Manager |
| Goal | Define work to be done. |
| Preconditions | At least one project exists. |
| Main flow | 1. Manager selects project and enters title, description, priority, estimated hours, start date, deadline. 2. Manager selects required skills and minimum levels. 3. Manager optionally selects prerequisite tasks. 4. System validates and saves the task as `Pending`, `assigned_to = NULL`. |
| Alternative flows | A1. Manager asks for a recommendation immediately → UC-05. |
| Exceptions | E1. Estimated hours ≤ 0 or deadline before start → error. E2. Dependency on itself or circular dependency → rejected. |
| Postconditions | Task stored with required skills and dependencies. |

### UC-04 Update Task Progress
| Field | Description |
|---|---|
| Actor | Manager |
| Goal | Record the actual progress of a task. |
| Preconditions | Task is assigned and not completed. |
| Main flow | 1. Manager enters new progress % and optional blocker note. 2. System saves the value in the task and adds a `Progress_History` row with expected % and note. 3. If progress ≥ 100 the task becomes `Completed`. 4. System triggers monitoring (UC-06). |
| Exceptions | E1. Value outside 0–100 → error. |
| Postconditions | Task and history updated. |

### UC-05 Get Assignment Recommendation
| Field | Description |
|---|---|
| Actors | Manager (primary), Operations Agent, Gemini API |
| Goal | Find the best employee for an unassigned task. |
| Preconditions | A task with status `Pending` and `assigned_to = NULL` exists. |
| Trigger | Task created, or manager presses "Recommend assignee". |
| Main flow | 1. System loads the task and required skills (`get_unassigned_tasks`). 2. System loads active employees with skills and capacity (`get_available_employees_with_skills`). 3. Python computes skill match, availability, eligibility and score for each employee. 4. Operations Agent (Gemini) writes a plain-language reason for the top candidate. 5. System saves a `PENDING` recommendation of type `ASSIGN_TASK`. 6. Manager reviews it (UC-08). |
| Alternative flows | A1. Several candidates → top candidate shown, others listed as alternatives. |
| Exceptions | E1. No eligible employee → system reports "no suitable employee" with reasons (missing skill / no capacity) and suggests adjusting the task or capacity. E2. Gemini failure → system shows the computed ranking without the generated explanation. |
| Postconditions | A `PENDING` recommendation exists. |

### UC-06 Monitor Progress & Risk
| Field | Description |
|---|---|
| Actors | Operations Agent, Gemini API |
| Goal | Detect delay risk as early as possible. |
| Preconditions | Tasks in status In Progress, Delayed or Blocked exist. |
| Trigger | Progress updated, or manager presses "Run monitoring". |
| Main flow | 1. System loads active tasks (`get_active_tasks_for_monitoring`). 2. Python computes expected progress and gap, and checks dependencies. 3. System assigns a risk level and updates task status (Delayed / Blocked) when needed. 4. Agent summarizes the evidence. 5. For Medium/High risk, the task is routed to the Problem-Solving Agent (UC-07). |
| Alternative flows | A1. All tasks Low risk → monitoring continues, nothing is sent. |
| Postconditions | Task statuses and risk levels updated. |

### UC-07 Diagnose Problem & Recommend Solution
| Field | Description |
|---|---|
| Actors | Problem-Solving Agent, Gemini API |
| Goal | Explain why a task is at risk and propose a fix. |
| Preconditions | A task was flagged Medium/High risk. |
| Main flow | 1. System loads the full context (`get_task_full_context`). 2. Agent identifies candidate causes (Overload, Blocked Dependency, Skill Mismatch, Unrealistic Deadline, Missing Information), each with evidence and confidence. 3. Agent proposes a solution (reassign, split, change priority, extend deadline, add support). 4. System validates the solution: skills, workload, dependencies. 5. System saves a `PENDING` recommendation with diagnosis summary, action payload, reasoning and confidence. |
| Alternative flows | A1. Evidence insufficient → diagnosis states "cause uncertain" and the agent proposes a low-risk action or asks the manager for more information. A2. Proposed solution fails validation → agent proposes the next option. |
| Exceptions | E1. Task not found → process stops with a message. E2. Invalid or non-JSON LLM output → retry once, then fail safely without saving. |
| Postconditions | A `PENDING` recommendation exists. |

### UC-08 Review Recommendation (Approve / Reject)
| Field | Description |
|---|---|
| Actor | Manager |
| Goal | Decide whether a recommendation is applied. |
| Preconditions | At least one `PENDING` recommendation exists. |
| Main flow | 1. Manager opens AI Operations page; system lists pending recommendations with reasoning and evidence. 2. Manager selects Approve or Reject and optionally writes a note. 3. System saves the decision atomically (`record_manager_decision`). 4. If approved, the backend validates the payload and executes it (e.g., `assign_task_to_employee`, deadline change). 5. UI refreshes with the new state. |
| Alternative flows | A1. Rejected → nothing changes; the decision is kept for audit. |
| Exceptions | E1. Recommendation already decided → blocked (one decision per recommendation). E2. Action invalid at execution time (e.g., employee no longer has capacity) → execution refused, manager informed. |
| Postconditions | Recommendation status APPROVED/REJECTED; `Approval_Logs` row created; data updated only if approved. |

### UC-09 View Dashboard & Reports
| Field | Description |
|---|---|
| Actor | Manager |
| Goal | See the state of operations at a glance. |
| Main flow | 1. Manager opens the Dashboard. 2. System shows project/task/employee counts, completed vs. delayed tasks, project completion %, high-risk tasks. 3. Manager opens Reports for project status, risks, delay causes and recommended solutions. |
| Postconditions | None (read-only). |
