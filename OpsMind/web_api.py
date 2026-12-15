"""FastAPI routes for the OpsMind workspace and its transactional services."""
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal
import csv
import io
import logging
import sqlite3
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from agent.schedule import assess_task_risk
from agent.workflow import run_operations
from config import settings
from database.db import get_connection, init_db
from database.queries import get_action_logs, get_task_full_context
from services import records
from services.ai_service import receive_problem_solving_output, request_assignment
from services.approval_service import decide, list_recommendations
from services.followups import list_followups
from services.capacity import capacity_profile, required_hours, recovery_window

ROOT = Path(__file__).resolve().parent
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Level = Annotated[int, Field(strict=True, ge=1, le=5)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Employee(Payload):
    name: Name
    role: Name
    capacity: float = Field(default=40, gt=0, le=168)
    workload: float = Field(default=0, ge=0, le=10000)
    status: Literal["Active", "On Leave", "Inactive"] = "Active"
    skills: dict[Name, Level] = Field(default_factory=dict)


class Project(Payload):
    name: Name
    description: str = Field(default="", max_length=10000)
    start: date
    end: date
    status: Literal["Active", "Completed", "On Hold"] = "Active"

    @model_validator(mode="after")
    def dates(self):
        if self.end < self.start:
            raise ValueError("End date must be on or after the start date.")
        return self


class Task(Payload):
    project_id: int = Field(gt=0)
    title: Name
    description: str = Field(default="", max_length=10000)
    priority: Literal["Low", "Medium", "High", "Critical"] = "Medium"
    hours: float = Field(gt=0, le=10000)
    start: date
    deadline: date
    skills: dict[Name, Level] = Field(default_factory=dict)
    dependencies: list[Annotated[int, Field(gt=0)]] = Field(default_factory=list)

    @model_validator(mode="after")
    def dates(self):
        if self.deadline < self.start:
            raise ValueError("Deadline must be on or after the start date.")
        if len(set(self.dependencies)) != len(self.dependencies):
            raise ValueError("Duplicate dependencies are not allowed.")
        return self


class Progress(Payload):
    progress: float = Field(ge=0, le=100)
    note: str = Field(default="", max_length=5000)
    remaining_hours: float | None = Field(default=None, ge=0, le=10000)


class Decision(Payload):
    decision: Literal["APPROVED", "REJECTED"]
    note: str = Field(default="", max_length=5000)


class Planning(Payload):
    use_llm: bool = False


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="OpsMind API", version="2.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)
allowed_hosts = [
    "localhost",
    "127.0.0.1",
    "[::1]",
    "testserver",
    "opsmind-ai-production.up.railway.app"
]

render_host = os.getenv("RAILWAY_PUBLIC_DOMAIN") or os.getenv("RENDER_EXTERNAL_HOSTNAME")

if render_host:
    allowed_hosts.append(render_host)

app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)



@app.middleware("http")
async def local_requests(request: Request, call_next):
    # Same-origin JSON writes prevent a remote website from driving localhost.
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Cross-origin writes are not allowed."}, status_code=403)
        if request.headers.get("x-opsmind-client") != "workspace":
            return JSONResponse({"detail": "Missing workspace request header."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif request.url.path == "/" or request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(ValueError)
async def invalid_request(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(sqlite3.IntegrityError)
async def invalid_reference(request, exc):
    return JSONResponse({"detail": "Invalid reference, duplicate entry, or invalid field value."}, status_code=409)


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    logging.getLogger("opsmind").error("Request failed (%s)", type(exc).__name__)
    return JSONResponse({"detail": "The operation could not finish. Check the server and model configuration, then retry."}, status_code=500)


def exists(table, record_id):
    with get_connection() as conn:
        if conn.execute(f"SELECT 1 FROM {table} WHERE id=?", (record_id,)).fetchone() is None:
            raise HTTPException(404, "Record not found.")


@app.get("/api/workspace")
def workspace():
    tasks = records.list_tasks()
    employees = records.list_employees()
    with get_connection() as conn:
        blocked = {r[0] for r in conn.execute("""SELECT DISTINCT d.task_id FROM Task_Dependencies d
            JOIN Tasks t ON t.id=d.depends_on_task_id WHERE t.status!='Completed'""")}
        skills = [dict(r) for r in conn.execute("SELECT * FROM Skills ORDER BY name")]
        horizon = recovery_window(date.today())
        window = {"id": -1, "start_date": horizon[0].isoformat(), "deadline": horizon[-1].isoformat(), "estimated_hours": 0}
        for employee in employees:
            employee.update(capacity_profile(conn, employee, window))
    for task in tasks:
        task["risk"] = assess_task_risk(task, blocked_dependencies=task["id"] in blocked)
    return {"tasks": tasks, "employees": employees, "projects": records.list_projects(),
            "recommendations": list_recommendations(), "activity": get_action_logs(), "skills": skills,
            "followups": list_followups(),
            "capacity_policy": "Mon-Fri. Effort is spread evenly; overdue work uses a five-workday recovery window. Explicit remaining hours take precedence over estimates.",
            "today": date.today().isoformat()}


@app.get("/api/settings")
def configuration():
    safe = settings.describe()
    from dotenv import dotenv_values
    from importlib.util import find_spec
    import os
    values = dotenv_values(ROOT / ".env.problem_solving")
    model = os.getenv("PROBLEM_SOLVING_MODEL") or values.get("PROBLEM_SOLVING_MODEL")
    key = os.getenv("PROBLEM_SOLVING_API_KEY") or values.get("PROBLEM_SOLVING_API_KEY")
    return {**{k: safe[k] for k in ("llm_provider", "openai_model", "gemini_model", "openai_api_key", "gemini_api_key")},
            "problem_solving_model": model or "NOT SET",
            "problem_solving_api_key": "CONFIGURED" if key else "NOT SET",
            "diagnosis_runtime": "READY" if find_spec("langchain_google_genai") else "NOT INSTALLED",
            "planning_runtime": "READY" if find_spec("langchain_openai") else "NOT INSTALLED",
            "workflow_runtime": "LangGraph" if find_spec("langgraph") else "Local routing"}


@app.post("/api/employees", status_code=201)
def add_employee(body: Employee):
    return {"id": records.save_employee(None, **body.model_dump())}


@app.put("/api/employees/{record_id}")
def edit_employee(record_id: int, body: Employee):
    exists("Employees", record_id)
    return {"id": records.save_employee(record_id, **body.model_dump())}


@app.post("/api/projects", status_code=201)
def add_project(body: Project):
    return {"id": records.save_project(None, **body.model_dump())}


@app.put("/api/projects/{record_id}")
def edit_project(record_id: int, body: Project):
    exists("Projects", record_id)
    return {"id": records.save_project(record_id, **body.model_dump())}


@app.post("/api/tasks", status_code=201)
def add_task(body: Task):
    return {"id": records.create_task(**body.model_dump())}


@app.put("/api/tasks/{record_id}")
def edit_task(record_id: int, body: Task):
    context = task_context(record_id)
    original = context["task"]
    if body.project_id != original["project_id"] or set(body.dependencies) != {d["dependency_task_id"] for d in context["dependencies"]}:
        raise ValueError("Project and dependencies cannot change after creation.")
    data = body.model_dump(exclude={"project_id", "dependencies"})
    records.update_task_details(record_id, **data)
    return {"id": record_id}


@app.delete("/api/records/{kind}/{record_id}")
def remove_record(kind: Literal["employee", "project", "task"], record_id: int):
    exists({"employee": "Employees", "project": "Projects", "task": "Tasks"}[kind], record_id)
    records.delete_unused_record(kind, record_id)
    return {"ok": True}


@app.get("/api/tasks/{task_id}")
def task_context(task_id: int):
    context = get_task_full_context(task_id)
    if context is None:
        raise HTTPException(404, "Task not found.")
    return context


@app.get("/api/tasks/{task_id}/capacity")
def task_capacity(task_id: int):
    from agent.workflow import _candidates
    from services.approval_service import employee_fits
    task = task_context(task_id)["task"]
    candidates = _candidates(task)
    for candidate in candidates:
        candidate["eligible"] = employee_fits(candidate, task)
        levels = {name.casefold(): level for name, level in candidate["skills"].items()}
        missing = [f"{name} level {level}" for name, level in task["required_skills"].items()
                   if levels.get(name.casefold(), 0) < level]
        issues = []
        if missing:
            issues.append("Missing required proficiency: " + ", ".join(missing))
        if candidate["available_hours"] + 1e-6 < required_hours(task):
            issues.append("Insufficient capacity within this planning window")
        candidate["eligibility_reason"] = "; ".join(issues) or "Required skills and dated capacity both fit."
    return {"task_id": task_id, "required_hours": required_hours(task), "candidates": candidates}


@app.post("/api/tasks/{task_id}/progress")
def progress(task_id: int, body: Progress):
    exists("Tasks", task_id)
    records.record_progress(task_id, body.progress, body.note, body.remaining_hours)
    return {"ok": True}


@app.post("/api/tasks/{task_id}/plan")
def plan(task_id: int, body: Planning):
    exists("Tasks", task_id)
    return jsonable_encoder(request_assignment(task_id, body.use_llm))


@app.post("/api/tasks/{task_id}/monitor")
def monitor(task_id: int):
    exists("Tasks", task_id)
    return jsonable_encoder(run_operations("monitor_task", task_id))


@app.post("/api/tasks/{task_id}/diagnose")
def diagnose(task_id: int):
    exists("Tasks", task_id)
    result = run_operations("monitor_task", task_id, diagnose=True)
    if result.get("problem_solving_output"):
        result["recommendation_id"] = receive_problem_solving_output(result["problem_solving_input"], result["problem_solving_output"])
    return jsonable_encoder(result)


@app.post("/api/recommendations/{record_id}/decision")
def review(record_id: int, body: Decision):
    exists("Agent_Recommendations", record_id)
    decide(record_id, body.decision, body.note)
    return {"ok": True}


@app.get("/api/export/tasks.csv")
def export_tasks():
    tasks = records.list_tasks()
    stream = io.StringIO(newline="")
    columns = list(tasks[0]) if tasks else ["id", "title", "status", "deadline"]
    writer = csv.DictWriter(stream, fieldnames=columns)
    writer.writeheader()
    for task in tasks:
        # Spreadsheet formula injection also applies to user-entered task titles.
        writer.writerow({k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v for k, v in task.items()})
    return Response(stream.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="opsmind-tasks.csv"'})


@app.get("/")
def index():
    return FileResponse(ROOT / "frontend/index.html")


app.mount("/assets", StaticFiles(directory=ROOT / "frontend"), name="assets")
