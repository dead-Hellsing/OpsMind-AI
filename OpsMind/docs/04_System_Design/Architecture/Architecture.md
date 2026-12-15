# 04 — System Design / Architecture

Source: `architecture.mmd`

```mermaid
flowchart TB
    MGR(["👤 Manager"])
    UI["<b>Browser workspace</b><br/>frontend/ · HTML, CSS, JavaScript"]
    BE["<b>FastAPI (web_api.py) and Python services</b><br/>employee / project / task services<br/>Calculations: skill match · score · expected progress · risk<br/>Approved-action executor (validate → execute)"]
    AI["<b>AI Layer — agents/ (LangGraph)</b><br/>workflow.py (state graph + approval interrupt)<br/>Operations Agent · Problem-Solving Agent"]
    LLM(["☁️ Gemini API"])
    DAL["<b>Data Access Layer — database/</b><br/>db.py (connection, init) · queries.py (read / write functions)"]
    SQL[("SQLite — opsmind.db<br/>10 tables")]
    MGR --> UI
    UI --> BE
    UI --> AI
    AI --> BE
    AI <--> LLM
    BE --> DAL
    AI --> DAL
    DAL --> SQL
```

## 1. Layers
| Layer | Responsibility | Folder |
|---|---|---|
| Presentation | Forms, tables, dashboard, approve/reject buttons | `frontend/` |
| Backend (services) | Input validation, business rules, deterministic calculations, execution of approved actions | `web_api.py`, `services/` |
| AI layer | LangGraph graph, the two agents, prompt construction, LLM output validation | `agents/` |
| Data access | Connection management, schema, all SQL | `database/` |
| Storage | SQLite file with 10 tables | `database/opsmind.db` |
| External | Gemini API for reasoning/explanation | — |

## 2. Project Structure
```
OpsMind/
├── run.py
├── web_api.py
├── frontend/
│   ├── index.html
│   └── app.js
├── database/
│   ├── __init__.py
│   ├── db.py
│   ├── schema.sql
│   ├── seed.py
│   ├── queries.py
│   └── opsmind.db
├── services/
│   ├── employee_service.py
│   ├── project_service.py
│   └── task_service.py
├── agents/
│   ├── operations_agent.py
│   ├── problem_solving_agent.py
│   └── workflow.py
└── data/
    └── dataset.csv        # purpose to be confirmed
```

## 3. Key Architectural Decisions
| # | Decision | Reason |
|---|---|---|
| AD-1 | Two agents instead of four | Less coordination overhead; responsibilities preserved. |
| AD-2 | Calculations in Python, explanations by the LLM | Reproducible, testable, no hallucinated numbers. |
| AD-3 | All DB access through `queries.py` | Keeps workload and progress history consistent; team members never write raw SQL. |
| AD-4 | Recommendations stored as `PENDING` and executed only after approval | Human-in-the-loop; full audit trail. |
| AD-5 | LangGraph for orchestration | Explicit state, conditional routing (risk → problem solving) and an approval interrupt. |
| AD-6 | SQLite | Zero-setup, sufficient for a single-manager SMB scenario and demos (`seed.py` resets state). |
| AD-7 | Gemini API as LLM | Team decision. Exact model name to be fixed in configuration. |

## 4. Quality Attributes
- **Reliability:** if Gemini fails, manual management and Python risk calculation still work.
- **Security:** API key from environment variables; never committed.
- **Extensibility:** adding an action type = a new `proposed_action` shape + executor branch in `services/`.
