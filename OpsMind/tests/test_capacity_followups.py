"""Business invariants for dated reservations and evidence-based follow-up."""
from datetime import date, timedelta
import json

from tests.test_web_api import client, setup_workspace, assign
from database.db import get_connection
from services.capacity import recovery_window


def next_monday():
    today = date.today()
    return today + timedelta(days=(7-today.weekday()) % 7 + 7)


def add_task(c, template, title, start, end, hours=40, dependencies=None):
    body = {**template, "title": title, "start": start.isoformat(), "deadline": end.isoformat(),
            "hours": hours, "dependencies": dependencies or []}
    response = c.post("/api/tasks", json=body)
    assert response.status_code == 201, response.text
    return response.json()["id"], body


def proposal(task, action):
    with get_connection() as conn:
        return conn.execute("""INSERT INTO Agent_Recommendations(agent_name,task_id,recommendation_type,proposed_action_json,reasoning)
            VALUES('Problem-Solving Agent',?,?,?,'Isolated test proposal')""",
                            (task, action["action"], json.dumps(action))).lastrowid


def test_separate_weeks_fit_but_overlapping_work_does_not(client):
    _, _, _, template = setup_workspace(client)
    monday = next_monday()
    first, _ = add_task(client, template, "Week one", monday, monday+timedelta(days=4))
    second, _ = add_task(client, template, "Week two", monday+timedelta(days=7), monday+timedelta(days=11))
    assign(client, first)
    assign(client, second)
    overlap, _ = add_task(client, template, "Conflicting work", monday, monday+timedelta(days=4), 8)
    result = client.post(f"/api/tasks/{overlap}/plan", json={}).json()
    assert not result.get("recommendation_id")
    assert client.get("/api/workspace").json()["employees"][0]["current_workload_hours"] == 80


def test_long_task_is_limited_per_day_not_by_its_total_estimate(client):
    _, _, _, template = setup_workspace(client)
    monday = next_monday()
    task, _ = add_task(client, template, "Two week deliverable", monday, monday+timedelta(days=11), 80)
    preview = client.get(f"/api/tasks/{task}/capacity").json()
    assert preview["candidates"][0]["available_hours"] == 80
    assert preview["candidates"][0]["eligible"]
    assign(client, task)
    impossible, _ = add_task(client, template, "Sixteen hours in a day", monday+timedelta(days=14), monday+timedelta(days=14), 16)
    assert not client.post(f"/api/tasks/{impossible}/plan", json={}).json().get("recommendation_id")


def test_model_tools_use_the_same_dated_capacity(client, monkeypatch):
    from database import repositories
    from tools.planning_tools import calculate_workload, check_availability
    monkeypatch.setattr(repositories, "_task_repo_instance", repositories.SQLiteTaskRepository())
    monkeypatch.setattr(repositories, "_employee_repo_instance", repositories.SQLiteEmployeeRepository())
    employee, _, _, template = setup_workspace(client)
    monday = next_monday()
    first, _ = add_task(client, template, "This week", monday, monday+timedelta(days=4))
    next_task, _ = add_task(client, template, "Next week", monday+timedelta(days=7), monday+timedelta(days=11), 20)
    assign(client, first)
    workload = calculate_workload.invoke({"employee_id": employee, "task_id": next_task})
    assert workload["remaining_capacity"] == 40
    assert check_availability.invoke({"employee_id": employee, "task_id": next_task})["can_take_task"]


def test_progress_percentage_does_not_free_labor_until_effort_is_reported(client):
    _, _, _, template = setup_workspace(client)
    monday = next_monday()
    task, _ = add_task(client, template, "Reserved week", monday, monday+timedelta(days=4))
    other, _ = add_task(client, template, "More work", monday, monday+timedelta(days=4), 8)
    assign(client, task)
    assert client.post(f"/api/tasks/{task}/progress", json={"progress": 80}).status_code == 200
    assert not client.get(f"/api/tasks/{other}/capacity").json()["candidates"][0]["eligible"]
    assert client.post(f"/api/tasks/{task}/progress", json={"progress": 80, "remaining_hours": 8}).status_code == 200
    assert client.get(f"/api/tasks/{other}/capacity").json()["candidates"][0]["available_hours"] == 32
    assign(client, other)


def test_approval_rechecks_dated_capacity_and_schedule_edits(client):
    _, _, _, template = setup_workspace(client)
    monday = next_monday()
    first, _ = add_task(client, template, "First week", monday, monday+timedelta(days=4))
    second, second_body = add_task(client, template, "Second week", monday+timedelta(days=7), monday+timedelta(days=11))
    competing, _ = add_task(client, template, "Another proposal", monday, monday+timedelta(days=4), 8)
    rec = client.post(f"/api/tasks/{competing}/plan", json={}).json()["recommendation_id"]
    assign(client, first)
    assert client.post(f"/api/recommendations/{rec}/decision", json={"decision": "APPROVED"}).status_code == 409
    assign(client, second)
    conflicting = {**second_body, "start": monday.isoformat(), "deadline": (monday+timedelta(days=4)).isoformat()}
    assert client.put(f"/api/tasks/{second}", json=conflicting).status_code == 409
    assert client.get(f"/api/tasks/{second}").json()["task"]["deadline"] == second_body["deadline"]


def test_overdue_work_remains_reserved_in_recovery_window(client):
    _, _, _, template = setup_workspace(client)
    today = date.today()
    old, _ = add_task(client, template, "Overdue work", today-timedelta(days=10), today-timedelta(days=2))
    assign(client, old)
    new, _ = add_task(client, template, "Current work", today, recovery_window(today)[-1], 8)
    candidate = client.get(f"/api/tasks/{new}/capacity").json()["candidates"][0]
    assert candidate["available_hours"] == 0
    assert not candidate["eligible"]


def test_extension_cannot_overbook_a_later_week(client):
    _, _, _, template = setup_workspace(client)
    monday = next_monday()
    first, _ = add_task(client, template, "First week", monday, monday+timedelta(days=4))
    second, _ = add_task(client, template, "Second week", monday+timedelta(days=7), monday+timedelta(days=11))
    assign(client, first)
    assign(client, second)
    rec = proposal(first, {"action": "EXTEND_DEADLINE", "new_deadline": (monday+timedelta(days=11)).isoformat()})
    assert client.post(f"/api/recommendations/{rec}/decision", json={"decision": "APPROVED"}).status_code == 409
    assert client.get(f"/api/tasks/{first}").json()["task"]["deadline"] == (monday+timedelta(days=4)).isoformat()


def test_followup_requires_new_delivery_and_not_just_an_execution(client):
    _, _, task, _ = setup_workspace(client)
    assign(client, task)
    def latest():
        return client.get("/api/workspace").json()["followups"][0]
    assert latest()["outcome"] == "AWAITING_UPDATE"
    client.post(f"/api/tasks/{task}/progress", json={"progress": 10, "note": "Delivered initial work"})
    assert latest()["outcome"] == "PROGRESS_OBSERVED"
    client.post(f"/api/tasks/{task}/progress", json={"progress": 10, "note": "No new delivery"})
    assert latest()["outcome"] == "NEEDS_REVIEW"
    client.post(f"/api/tasks/{task}/progress", json={"progress": 100})
    assert latest()["outcome"] == "COMPLETED"


def test_deadline_extension_cannot_claim_delivery_success(client):
    _, _, task, template = setup_workspace(client)
    assign(client, task)
    rec = proposal(task, {"action": "EXTEND_DEADLINE", "new_deadline": (date.today()+timedelta(days=20)).isoformat()})
    assert client.post(f"/api/recommendations/{rec}/decision", json={"decision": "APPROVED"}).status_code == 200
    followups = client.get("/api/workspace").json()["followups"]
    assert followups[0]["outcome"] == "AWAITING_UPDATE"
    assert followups[1]["outcome"] == "SUPERSEDED"
    assert all(not o["has_update"] for o in followups[0]["observations"])


def test_split_followup_tracks_both_parts(client):
    employee, _, task, _ = setup_workspace(client)
    assign(client, task)
    target = client.post("/api/employees", json={"name": "Mona", "role": "Engineer", "skills": {"Python": 4}}).json()["id"]
    rec = proposal(task, {"action": "SPLIT_TASK", "from_employee_id": employee, "to_employee_id": target,
                          "original_hours": 8, "subtask_title": "API tests", "subtask_hours": 3,
                          "delegated_scope": "Write API tests", "retained_scope": "Implement API endpoints",
                          "required_skills": {"Python": 3}})
    assert client.post(f"/api/recommendations/{rec}/decision", json={"decision": "APPROVED"}).status_code == 200
    followup = client.get("/api/workspace").json()["followups"][0]
    assert len(followup["observations"]) == 2
    child = next(o["task_id"] for o in followup["observations"] if o["task_id"] != task)
    client.post(f"/api/tasks/{task}/progress", json={"progress": 100})
    assert client.get("/api/workspace").json()["followups"][0]["outcome"] != "COMPLETED"
    client.post(f"/api/tasks/{child}/progress", json={"progress": 5})
    client.post(f"/api/tasks/{child}/progress", json={"progress": 5, "note": "No further delivery"})
    assert client.get("/api/workspace").json()["followups"][0]["outcome"] == "NEEDS_REVIEW"
    client.post(f"/api/tasks/{child}/progress", json={"progress": 100})
    assert client.get("/api/workspace").json()["followups"][0]["outcome"] == "COMPLETED"
