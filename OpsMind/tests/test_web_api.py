"""Isolated API and transaction tests: never write the team's operational DB."""
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from database.db import get_connection
from web_api import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    with TestClient(app, headers={"X-OpsMind-Client": "workspace"}) as c:
        yield c


def setup_workspace(c):
    start = date.today().isoformat()
    end = (date.today() + timedelta(days=10)).isoformat()
    e = c.post("/api/employees", json={"name": "Ahmed", "role": "Engineer", "skills": {"Python": 4}})
    assert e.status_code == 201, e.text
    p = c.post("/api/projects", json={"name": "Operations", "start": start, "end": end})
    assert p.status_code == 201, p.text
    body = {"project_id": p.json()["id"], "title": "Build API", "hours": 8,
            "start": start, "deadline": end, "skills": {"Python": 3}}
    t = c.post("/api/tasks", json=body)
    assert t.status_code == 201, t.text
    return e.json()["id"], p.json()["id"], t.json()["id"], body


def assign(c, task_id):
    result = c.post(f"/api/tasks/{task_id}/plan", json={})
    assert result.status_code == 200, result.text
    recommendation = result.json()["recommendation_id"]
    result = c.post(f"/api/recommendations/{recommendation}/decision", json={"decision": "APPROVED"})
    assert result.status_code == 200, result.text
    return recommendation


def test_full_assignment_approval_progress_audit(client):
    _, _, task, _ = setup_workspace(client)
    first = client.post(f"/api/tasks/{task}/plan", json={}).json()["recommendation_id"]
    second = client.post(f"/api/tasks/{task}/plan", json={}).json()["recommendation_id"]
    assert first == second
    assert client.get("/api/workspace").json()["employees"][0]["current_workload_hours"] == 0
    recommendation = assign(client, task)
    result = client.get("/api/workspace").json()
    assert result["employees"][0]["current_workload_hours"] == 8
    assert len(result["activity"]) == 1
    assert result["recommendations"][0]["status"] == "APPROVED"
    assert client.post(f"/api/recommendations/{recommendation}/decision", json={"decision": "APPROVED"}).status_code == 409
    assert client.post(f"/api/tasks/{task}/progress", json={"progress": 100, "note": "Delivered"}).status_code == 200
    assert client.get("/api/workspace").json()["employees"][0]["current_workload_hours"] == 0
    assert client.post(f"/api/tasks/{task}/progress", json={"progress": 100}).status_code == 409
    assert client.get(f"/api/tasks/{task}").json()["progress_history"][0]["blocker_note"] == "Delivered"


def test_stale_capacity_rolls_back_approval(client):
    employee, _, task, _ = setup_workspace(client)
    rec = client.post(f"/api/tasks/{task}/plan", json={}).json()["recommendation_id"]
    client.put(f"/api/employees/{employee}", json={"name": "Ahmed", "role": "Engineer", "workload": 39, "skills": {"Python": 4}})
    assert client.post(f"/api/recommendations/{rec}/decision", json={"decision": "APPROVED"}).status_code == 409
    data = client.get("/api/workspace").json()
    assert data["recommendations"][0]["status"] == "PENDING"
    assert not data["activity"]
    assert data["tasks"][0]["assigned_to"] is None
    assert data["employees"][0]["current_workload_hours"] == 39


def test_dependency_edit_and_release(client):
    _, _, parent, body = setup_workspace(client)
    body.update(title="Dependent task", dependencies=[parent])
    child = client.post("/api/tasks", json=body).json()["id"]
    assert client.put(f"/api/tasks/{child}", json={**body, "title": "Updated task"}).status_code == 200
    assign(client, parent)
    assign(client, child)
    assert client.get(f"/api/tasks/{child}").json()["task"]["status"] == "Blocked"
    assert client.post(f"/api/tasks/{child}/progress", json={"progress": 100}).status_code == 409
    assert client.post(f"/api/tasks/{parent}/progress", json={"progress": 100}).status_code == 200
    assert client.get(f"/api/tasks/{child}").json()["task"]["status"] == "In Progress"
    assert client.post(f"/api/tasks/{child}/progress", json={"progress": 100}).status_code == 200


def test_rejection_does_not_execute(client):
    _, _, task, _ = setup_workspace(client)
    rec = client.post(f"/api/tasks/{task}/plan", json={}).json()["recommendation_id"]
    assert client.post(f"/api/recommendations/{rec}/decision", json={"decision": "REJECTED", "note": "Replan"}).status_code == 200
    data = client.get("/api/workspace").json()
    assert data["recommendations"][0]["manager_note"] == "Replan"
    assert data["recommendations"][0]["status"] == "REJECTED"
    assert not data["activity"]
    assert data["employees"][0]["current_workload_hours"] == 0


def test_validation_references_and_safe_deletion(client):
    employee, project, task, body = setup_workspace(client)
    for changes in ({"title": "   "}, {"hours": -1}, {"deadline": "2000-01-01"}, {"priority": "invalid"}, {"skills": {"Python": 6}}):
        assert client.post("/api/tasks", json={**body, **changes}).status_code == 422
    assert client.post("/api/tasks", json={**body, "project_id": 99999}).status_code == 409
    assert client.get("/api/tasks/9999").status_code == 404
    assert client.delete(f"/api/records/project/{project}").status_code == 409
    assert client.delete(f"/api/records/task/{task}").status_code == 200
    assert client.delete(f"/api/records/project/{project}").status_code == 200
    assert client.delete(f"/api/records/employee/{employee}").status_code == 200
    assert not client.get("/api/workspace").json()["tasks"]


def test_local_security_secret_privacy_and_export(client, monkeypatch):
    _, _, task, body = setup_workspace(client)
    assert client.post(f"/api/tasks/{task}/plan", json={}, headers={"Origin": "https://external.example"}).status_code == 403
    assert client.get("/api/workspace", headers={"Host": "external.example"}).status_code == 400
    with TestClient(app) as bare:
        assert bare.post(f"/api/tasks/{task}/plan", json={}).status_code == 403
    monkeypatch.setenv("GEMINI_API_KEY", "private-test-secret")
    monkeypatch.setenv("PROBLEM_SOLVING_API_KEY", "private-test-secret")
    safe = client.get("/api/settings")
    assert "private-test-secret" not in safe.text
    assert safe.json()["problem_solving_api_key"] == "CONFIGURED"
    client.put(f"/api/tasks/{task}", json={**body, "title": '=HYPERLINK("bad")'})
    export = client.get("/api/export/tasks.csv")
    assert export.status_code == 200
    assert "'=HYPERLINK" in export.text
    assert client.get("/").status_code == 200
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/.env").status_code == 404


def test_seed_refuses_overwrite_even_when_imported(client):
    from database.seed import seed_from_csv
    setup_workspace(client)
    with pytest.raises(ValueError, match="already contains data"):
        seed_from_csv()
    assert len(client.get("/api/workspace").json()["employees"]) == 1


def test_monitoring_and_project_completion_rules(client):
    _, project, task, body = setup_workspace(client)
    update = {"name": "Operations", "start": body["start"], "end": body["deadline"], "status": "Completed"}
    assert client.put(f"/api/projects/{project}", json=update).status_code == 409
    assign(client, task)
    monitored = client.post(f"/api/tasks/{task}/monitor")
    assert monitored.status_code == 200, monitored.text
    assert monitored.json()["monitoring_report"]["task_id"] == task
    assert monitored.json()["monitoring_report"]["deadline"] == body["deadline"]
    assert client.post(f"/api/tasks/{task}/progress", json={"progress": 100}).status_code == 200
    assert client.put(f"/api/projects/{project}", json=update).status_code == 200
    assert client.post("/api/tasks", json=body).status_code == 409


def test_delayed_task_handoff_diagnosis_and_approval(client, monkeypatch):
    from agent.problem_solving_contract import ProblemSolvingOutput
    import agent.problem_solving_agent
    employee, _, task, body = setup_workspace(client)
    target = client.post("/api/employees", json={"name": "Mona", "role": "Engineer", "skills": {"Python": 4}}).json()["id"]
    assign(client, task)
    with get_connection() as conn:
        conn.execute("UPDATE Tasks SET start_date=?,deadline=? WHERE id=?",
                     ((date.today()-timedelta(days=10)).isoformat(), (date.today()-timedelta(days=2)).isoformat(), task))
    def fake_diagnosis(payload):
        assert payload.task_id == task
        assert payload.monitoring_report.requires_problem_solving_review
        return ProblemSolvingOutput.model_validate({
            "task_id": task, "diagnosis_summary": "Task requires a different owner.",
            "causes": [{"cause": "Documented scheduling conflict", "evidence": ["Test-provided evidence"], "confidence": .8}],
            "uncertain": True, "reasoning": "Manager should review the suggested reassignment.",
            "proposed_action": {"action": "REASSIGN", "from_employee_id": employee, "to_employee_id": target}})
    monkeypatch.setattr(agent.problem_solving_agent, "analyze_problem", fake_diagnosis)
    response = client.post(f"/api/tasks/{task}/diagnose")
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["problem_solving_input"]["task_id"] == task
    assert client.get(f"/api/tasks/{task}").json()["task"]["assigned_to"] == employee
    assert client.post(f"/api/recommendations/{result['recommendation_id']}/decision", json={"decision": "APPROVED"}).status_code == 200
    assert client.get(f"/api/tasks/{task}").json()["task"]["assigned_to"] == target


@pytest.mark.parametrize("action", ["REASSIGN", "EXTEND_DEADLINE", "CHANGE_PRIORITY", "SPLIT_TASK"])
def test_supported_problem_solving_actions(client, action):
    employee, project, task, body = setup_workspace(client)
    assign(client, task)
    target = client.post("/api/employees", json={"name": "Mona", "role": "Engineer", "skills": {"Python": 4}}).json()["id"]
    payload = {
        "REASSIGN": {"action": action, "from_employee_id": employee, "to_employee_id": target},
        "EXTEND_DEADLINE": {"action": action, "new_deadline": (date.today()+timedelta(days=15)).isoformat()},
        "CHANGE_PRIORITY": {"action": action, "old_priority": "Medium", "new_priority": "High"},
        "SPLIT_TASK": {"action": action, "from_employee_id": employee, "to_employee_id": target,
                       "original_hours": 8, "subtask_title": "API tests", "subtask_hours": 3,
                       "delegated_scope": "Write API contract tests", "retained_scope": "Implement API endpoints",
                       "required_skills": {"Python": 3}},
    }[action]
    with get_connection() as conn:
        rec = conn.execute("""INSERT INTO Agent_Recommendations(agent_name,task_id,recommendation_type,proposed_action_json,reasoning)
            VALUES('Problem-Solving Agent',?,?,?,'Verified test proposal')""", (task, action, json.dumps(payload))).lastrowid
    response = client.post(f"/api/recommendations/{rec}/decision", json={"decision": "APPROVED"})
    assert response.status_code == 200, response.text
    data = client.get("/api/workspace").json()
    current = next(t for t in data["tasks"] if t["id"] == task)
    assert len(data["activity"]) == 2
    if action == "REASSIGN":
        assert current["assigned_to"] == target
    elif action == "EXTEND_DEADLINE":
        assert current["deadline"] == payload["new_deadline"]
    elif action == "CHANGE_PRIORITY":
        assert current["priority"] == "High"
    else:
        assert current["estimated_hours"] == 5
        assert len(data["tasks"]) == 2
        assert sum(e["current_workload_hours"] for e in data["employees"]) == 8


def test_frontend_files_revalidate_after_updates(client):
    for route in ("/", "/assets/app.js", "/assets/skill-picker.js", "/assets/setup-guide.css"):
        response = client.get(route)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-cache"

    client_asset = client.get("/assets/app.js")
    unchanged = client.get("/assets/app.js", headers={"If-None-Match": client_asset.headers["etag"]})
    assert unchanged.status_code == 304
    assert unchanged.headers["cache-control"] == "no-cache"
