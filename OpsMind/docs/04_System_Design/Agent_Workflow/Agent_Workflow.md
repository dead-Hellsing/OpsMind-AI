# 04 — System Design / Agent Workflow

## 1. LangGraph State Machine
![LangGraph workflow](langgraph_workflow.png)

Source: `langgraph_workflow.mmd`

## 2. End-to-End Sequence
![Sequence](sequence_diagram.png)

Source: `sequence_diagram.mmd`

## 3. Agent Specifications

### 3.1 Operations Agent (Planning + Monitoring)
| Item | Planning | Monitoring |
|---|---|---|
| Trigger | New unassigned task / manager request | Progress updated / manager request |
| Reads | `get_unassigned_tasks()`, `get_available_employees_with_skills()` | `get_active_tasks_for_monitoring()` |
| Python computes | Skill match, availability, eligibility, score (SRS BR-01–03) | Expected progress, gap, risk level, dependency check (BR-04–06) |
| LLM does | Explains why the top candidate fits | Summarizes the evidence of the risk |
| Output | Suggested employee + reason + score → `ASSIGN_TASK` recommendation (PENDING) | Risk level + delayed tasks + evidence; routes Medium/High to Problem-Solving Agent |
| Writes | `save_agent_recommendation(...)` | Task status (`Delayed` / `Blocked`) |

### 3.2 Problem-Solving Agent (Diagnosis + Decision)
| Item | Description |
|---|---|
| Trigger | Task flagged Medium/High risk |
| Reads | `get_task_full_context(task_id)`: task, assignee (workload, skills, active tasks), progress history with blocker notes, dependencies |
| Diagnosis | Chooses from: Employee Overload, Blocked Dependency, Skill Mismatch, Unrealistic Deadline, Missing Information. Each with evidence + confidence. If evidence is insufficient → "cause uncertain". |
| Decision | Proposes: `REASSIGN`, `SPLIT_TASK`, `EXTEND_DEADLINE`, change priority, add supporting employee |
| Validation | Python checks skills, free capacity and dependencies of the proposed solution before saving |
| Output | Problem analyzed, probable causes, evidence, proposed action, reason, expected impact → recommendation (PENDING) |

## 4. Diagnosis Rules (Proposed evidence mapping)
| Cause | Evidence the agent may cite |
|---|---|
| Employee Overload | Assignee workload ≥ 85% (or several active tasks) and progress gap |
| Blocked Dependency | A prerequisite task is not Completed / task status Blocked |
| Skill Mismatch | Assignee level below `required_level` for a required skill |
| Unrealistic Deadline | `estimated_hours` greater than hours available before the deadline |
| Missing Information | Blocker notes mention missing requirements/info, or no progress history |
| Uncertain | None of the above supported by data |

## 5. Shared State (LangGraph)
Suggested state fields passed between nodes:
```
{
  "mode": "planning" | "monitoring",
  "task_id": int,
  "candidates": [ {employee_id, skill_match, availability, score} ],
  "risk": { "level": "Low|Medium|High", "gap": float, "evidence": [str] },
  "context": <get_task_full_context result>,
  "diagnosis": { "causes": [ {cause, evidence, confidence} ], "uncertain": bool },
  "recommendation_id": int | None,
  "decision": "APPROVED" | "REJECTED" | None
}
```

## 6. Interaction Rules
1. Agents never write task assignments directly; they only create `PENDING` recommendations.
2. The recommendation stays pending until the manager records a decision from the web Approval center.
3. Only `APPROVED` recommendations reach the executor in `services/`, which re-validates before writing.
4. LLM output must be valid JSON with required fields and existing IDs; otherwise retry once, then fail safely.
5. Prompts contain only data loaded from the database; no invented facts.

## 7. Worked Example (seed scenarios)
- **Task #3 "Build Login API"** (needs Python 4, SQL 4, 10 h): Ahmed (Python 5, SQL 4, 20 h free) qualifies; Omar has only 4 h free; Ali lacks Python; Sara lacks SQL; Mona is On Leave → recommendation: assign Ahmed.
- **Task #1 "Database Migration"** (30% actual vs 75% expected, assignee Omar at 90%): High risk → diagnosis *Employee Overload* with evidence (workload 90%, blocker note about another project) → proposal: reassign to a less-loaded qualified employee, or extend the deadline.
- **Task #2 "Build User Profile API"** (Blocked, depends on Task #1): diagnosis *Blocked Dependency*.
- **Task #4** (50% vs 48%): Low risk, no escalation.
