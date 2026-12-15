# OpsMind AI — Final Report
**Intelligent Operations Management System**

| | |
|---|---|
| Course | Generative & Agentic AI Systems [TO COMPLETE: module / assignment] |
| University | [TO COMPLETE] |
| Team | [TO COMPLETE: names and roles] |
| Supervisor | [TO COMPLETE] |
| Date | November 2026 |

> Sections marked **[TO COMPLETE]** require real results from implementation and testing; nothing in them has been invented.

---

## 1. Abstract
OpsMind AI is a system that helps managers of small and medium-sized companies manage projects, employees and tasks. Two AI agents built with LangGraph and the Gemini API recommend task assignments, monitor progress and delay risk, diagnose the causes of delays using evidence from the data, and propose solutions. Calculations are performed by deterministic Python code, and every recommendation requires manager approval before the system changes any data.

## 2. Introduction
### 2.1 Background
Small companies often manage work manually. Wrong task assignments, overloaded employees and late discovery of delays reduce productivity.

### 2.2 Problem statement
- Tasks are assigned to employees with unsuitable skills.
- Employees are loaded beyond capacity.
- Delays are discovered after it is too late.
- The real cause of a delay is unknown.
- Corrective decisions are random rather than evidence-based.
- Following several projects continuously is hard.

### 2.3 Objectives
1. Store and manage employees, skills, projects, tasks and dependencies.
2. Recommend the best employee for a task by balancing skill match and available capacity.
3. Detect delay risk early by comparing expected and actual progress.
4. Diagnose delay causes with supporting evidence and without inventing causes.
5. Propose actionable solutions validated against skills, workload and dependencies.
6. Keep the manager in control through an approval workflow with a full audit trail.

### 2.4 Scope
See `01_Project_Overview` (in scope / out of scope).

## 3. Related Concepts
- **Agentic AI and multi-agent systems:** specialized agents with clear inputs/outputs.
- **LangGraph:** graph-based orchestration with shared state, conditional edges and human-in-the-loop interrupts.
- **LLM + deterministic tools:** numeric work in code; language models for reasoning, explanation and structuring.
- **Human-in-the-loop decision support.**
- [TO COMPLETE: add references / literature the course expects]

## 4. Requirements Summary
41 functional requirements (employees/skills, projects, tasks, planning, monitoring, diagnosis/decision, approval/execution, dashboard/reports) and 12 non-functional requirements (correctness, AI reliability, safety, integrity, performance, usability, maintainability, testability, failure handling, security, localization, auditability). Full details: `02_SRS/SRS.md`.

## 5. System Design
### 5.1 Architecture
Browser UI → FastAPI → Python services → SQLite through a data access layer; AI layer (LangGraph + Gemini) sits beside the backend and uses the same data layer. See `04_System_Design/Architecture`.

### 5.2 Database
10 tables: Employees, Skills, Employee_Skills, Projects, Tasks, Task_Skills, Task_Dependencies, Progress_History, Agent_Recommendations, Approval_Logs. See `04_System_Design/ERD`.

### 5.3 Agents and workflow
- **Operations Agent** (Planning + Monitoring).
- **Problem-Solving Agent** (Diagnosis + Decision).
- Flow: manager creates task → recommendation → approval → monitoring → risk → diagnosis → recommendation → approval → execution → dashboard update.
See `04_System_Design/Agent_Workflow`.

### 5.4 Design evolution
The first design had four agents (Planning, Monitoring, Diagnosis, Decision). They were merged into two to reduce coordination complexity while keeping all responsibilities.

### 5.5 Key algorithms (proposed, to be confirmed)
- Skill match, eligibility, assignment score (`0.6 × skill + 0.4 × availability`).
- Expected progress from elapsed time; risk levels from the progress gap.
See SRS §5.

## 6. Implementation
| Component | Status | Notes |
|---|---|---|
| Database schema, seed, data access layer | Implemented | 10 tables, 9 query functions, seeded scenarios |
| Backend services | [TO COMPLETE] | |
| Operations Agent | [TO COMPLETE] | |
| Problem-Solving Agent | [TO COMPLETE] | |
| LangGraph workflow | [TO COMPLETE] | |
| Web interface | [TO COMPLETE] | |
| Gemini integration | [TO COMPLETE] | model name, prompts, output validation |

### 6.1 Technologies
Python, FastAPI, HTML/CSS/JavaScript, SQLite, LangGraph, Gemini API.

### 6.2 Screenshots
[TO COMPLETE: dashboard, employees, tasks, AI operations (recommendation + approve/reject)]

## 7. Testing
Test plan and 61 test cases based on the seeded scenarios: `05_Testing`.
Results: [TO COMPLETE: pass/fail summary, defects found and fixed].

## 8. Results and Discussion
[TO COMPLETE]
Suggested content:
- Outcome of the four seeded scenarios (assignment of Task #3; overload diagnosis on Task #1; blocked dependency on Task #2; low-risk control Task #4).
- Quality of the agents' explanations; cases of "cause uncertain".
- Latency and failure handling of the Gemini API.

## 9. Limitations
- Single manager, no authentication or roles.
- Progress updated manually; no integration with time-tracking tools.
- Workload is a simple hours model; absences, meetings and skill growth are not modeled.
- Scoring weights and risk thresholds are heuristic.
- LLM output can still be imperfect; mitigated by validation and manager approval.
- `Action_Logs` not implemented (audit relies on `Approval_Logs` and recommendation status).

## 10. Future Work
- ML model to predict delay probability (originally optional).
- Multi-user roles (employee view, authentication).
- Notifications (email/chat).
- Learning from past approvals/rejections.
- Gantt/critical-path view and richer dependency analysis.
- Integrations with existing project tools.

## 11. Conclusion
OpsMind AI combines deterministic computation, two collaborating agents and a human approval step to turn raw project data into explainable, actionable recommendations. [TO COMPLETE: final statement after results.]

## 12. Team Contributions
| Member | Contribution |
|---|---|
| [TO COMPLETE] | Web interface |
| [TO COMPLETE] | Backend services |
| [TO COMPLETE] | AI agents / LangGraph |
| [TO COMPLETE] | Database / data access |
| [TO COMPLETE] | Documentation |

## 13. References
- LangGraph documentation.
- Gemini API documentation.
- FastAPI and browser API documentation.
- SQLite documentation.
- [TO COMPLETE: course materials and papers]

## Appendices
- A. SRS — `02_SRS/SRS.md`
- B. Use cases — `03_Use_Cases/Use_Cases.md`
- C. ERD and data dictionary — `04_System_Design/ERD/ERD.md`
- D. Architecture — `04_System_Design/Architecture/Architecture.md`
- E. Agent workflow — `04_System_Design/Agent_Workflow/Agent_Workflow.md`
- F. Test plan and cases — `05_Testing/Test_Plan_and_Cases.md`
