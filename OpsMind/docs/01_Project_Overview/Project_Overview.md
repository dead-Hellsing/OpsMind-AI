# 01 — Project Overview

## 1. Project Name
**OpsMind AI — Intelligent Operations Management System**

## 2. Summary
OpsMind AI helps managers of small and medium-sized companies organize projects, employees and tasks, track execution, detect delays early, analyze their causes, and receive suggested solutions from AI agents. The manager always makes the final decision; the system never changes data on its own.

## 3. Problem Statement
Small companies commonly suffer from:
- Tasks assigned to employees whose skills do not fit.
- Employees loaded beyond their capacity.
- Delays discovered too late.
- No clear understanding of the real cause of a delay.
- Ad-hoc, unsupported decisions when fixing problems.
- Difficulty following the state of several projects continuously.

## 4. Proposed Solution
One system that stores company data (employees, skills, projects, tasks) and uses **two AI agents**, coordinated by LangGraph, to support the manager:

| Agent | Responsibility |
|---|---|
| **Operations Agent** (Planning + Monitoring) | Recommends the best employee for a new task; compares actual vs. expected progress; detects delay risk. |
| **Problem-Solving Agent** (Diagnosis + Decision) | Diagnoses likely causes of a risky task using evidence; proposes a solution (reassign, split, change priority, extend deadline, add support). |

A **Manager Approval** step sits between every recommendation and any change to the data.

## 5. Key Design Principles
1. **Deterministic calculations in Python, explanation in the LLM.** Skill match, workload, expected progress and risk level are computed by Python code (repeatable and testable). The LLM (Gemini) organizes, explains and phrases the result.
2. **Human-in-the-loop.** Recommendations are stored as `PENDING`; only an `APPROVED` recommendation is executed by the backend.
3. **No invented causes.** If the evidence is insufficient, the Problem-Solving Agent must answer "cause uncertain".
4. **Single data access layer.** Agents, services and UI talk to SQLite only through `database/db.py` and `database/queries.py`.
5. **Auditability.** Every recommendation and every manager decision is stored.

## 6. Scope
### In scope
- Dashboard (projects, tasks, completed/delayed, employees, project progress, high-risk tasks).
- Employee, skill, project and task management (including task dependencies and progress updates).
- Operations Agent: assignment recommendation and progress/risk monitoring.
- Problem-Solving Agent: diagnosis and solution recommendation.
- Manager approval workflow and audit logs.
- Reports and recommendations view.

### Out of scope (current version)
- Multi-user login / role-based access (single manager assumed).
- Machine-learning delay prediction (optional future work).
- Automatic execution of any action without approval.
- Notifications (email / chat).
- Time-tracking integration or external project tools.

## 7. Technology Stack
| Layer | Technology |
|---|---|
| UI | HTML, CSS, and JavaScript |
| Backend | Python (services layer) |
| Database | SQLite (`database/opsmind.db`, 10 tables) |
| AI orchestration | LangGraph |
| LLM | Gemini API |

## 8. Stakeholders and Users
| Stakeholder | Interest |
|---|---|
| Manager (primary user) | Plans, monitors, approves/rejects recommendations |
| Employees | Their tasks and workload are affected (not direct users in this version) |
| Development team | Builds UI, backend, agents and database |
| Course instructor / evaluators | Evaluates the system and documentation |

## 9. Expected Benefits
- Better task-to-employee matching.
- Earlier warning of delays.
- Evidence-based explanation of delays.
- Faster, more consistent decisions with a full audit trail.

## 10. Team Work Split (from the project design)
| Area | Folder |
|---|---|
| Web UI and API | `frontend/`, `web_api.py` |
| Backend services | `services/` |
| AI agents + LangGraph | `agents/` |
| Database + data access | `database/` |
| Documentation | `OpsMind Documentation/` |

## 11. Evolution of the Design
The initial idea used four agents (Planning, Monitoring, Diagnosis, Decision). The design was simplified to two agents by merging Planning + Monitoring into the Operations Agent and Diagnosis + Decision into the Problem-Solving Agent. This reduces coordination overhead while keeping every original responsibility.

| Old design | New design |
|---|---|
| Planning Agent | Operations Agent |
| Monitoring Agent | Operations Agent |
| Diagnosis Agent | Problem-Solving Agent |
| Decision Agent | Problem-Solving Agent |
