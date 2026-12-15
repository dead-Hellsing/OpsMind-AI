"""Manager decisions and audited application of supported recommendations."""
import json
from datetime import date

from database.db import get_connection
from services.capacity import capacity_profile, required_hours, with_effort


def list_recommendations():
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT r.*, t.title AS task_title, a.manager_note, a.decided_at
               FROM Agent_Recommendations r JOIN Tasks t ON t.id=r.task_id
               LEFT JOIN Approval_Logs a ON a.recommendation_id=r.id ORDER BY r.id DESC"""
        )
        result = [dict(row) for row in rows]
    for row in result:
        row["proposed_action"] = json.loads(row.pop("proposed_action_json"))
    return result


def employee_fits(employee, task):
    levels = {name.casefold(): level for name, level in employee["skills"].items()}
    return (
        employee["available_hours"] + 1e-6 >= required_hours(task)
        and all(levels.get(name.casefold(), 0) >= level for name, level in task["required_skills"].items())
    )


def _apply_assignment(conn, task, employee_id):
    employee = conn.execute("SELECT * FROM Employees WHERE id=? AND status='Active'", (employee_id,)).fetchone()
    if not employee or task["assigned_to"] == employee_id:
        raise ValueError("Choose a different active employee.")
    mismatch = conn.execute(
        """SELECT 1 FROM Task_Skills ts LEFT JOIN Employee_Skills es
           ON es.skill_id=ts.skill_id AND es.employee_id=?
           WHERE ts.task_id=? AND coalesce(es.proficiency_level,0)<ts.required_level LIMIT 1""",
        (employee_id, task["id"]),
    ).fetchone()
    hours = task["estimated_hours"]
    dated_task = with_effort(conn, task)
    capacity = capacity_profile(conn, employee, dated_task, exclude_task_id=task["id"])
    if mismatch or capacity["available_hours"] + 1e-6 < required_hours(dated_task):
        raise ValueError("The proposed employee no longer meets skill or capacity requirements.")
    if task["assigned_to"] is not None:
        conn.execute(
            "UPDATE Employees SET current_workload_hours=max(0,current_workload_hours-?) WHERE id=?",
            (hours, task["assigned_to"]),
        )
    conn.execute(
        "UPDATE Employees SET current_workload_hours=current_workload_hours+? WHERE id=?", (hours, employee_id)
    )
    blocked = conn.execute(
        """SELECT 1 FROM Task_Dependencies d JOIN Tasks t ON t.id=d.depends_on_task_id
           WHERE d.task_id=? AND t.status != 'Completed' LIMIT 1""", (task["id"],)
    ).fetchone()
    status = "Blocked" if blocked else "Delayed" if task["status"] == "Delayed" else "In Progress"
    conn.execute(
        "UPDATE Tasks SET assigned_to=?, status=? WHERE id=?", (employee_id, status, task["id"])
    )
    return {"old_employee_id": task["assigned_to"], "new_employee_id": employee_id}


def _apply_split(conn, task, raw):
    from agent.problem_solving_contract import SplitTask

    part = SplitTask.model_validate(raw)
    part.check_scope(task)
    effort = with_effort(conn, task)["remaining_hours"]
    if effort is not None and part.subtask_hours >= effort:
        raise ValueError("The delegated hours must leave some reported remaining work with the original owner.")
    duplicate = conn.execute(
        """SELECT 1 FROM Task_Subtasks x JOIN Tasks t ON t.id=x.child_id
           WHERE x.parent_id=? AND lower(trim(t.title))=lower(trim(?))""",
        (task["id"], part.subtask_title),
    ).fetchone()
    if duplicate:
        raise ValueError("This subtask already exists.")
    child_id = conn.execute(
        """INSERT INTO Tasks(project_id,title,description,priority,estimated_hours,start_date,deadline)
           VALUES(?,?,?,?,?,?,?)""",
        (task["project_id"], part.subtask_title.strip(), part.delegated_scope, task["priority"],
         part.subtask_hours, task["start_date"], task["deadline"]),
    ).lastrowid
    conn.execute("INSERT INTO Task_Subtasks(child_id,parent_id) VALUES(?,?)", (child_id, task["id"]))
    for name, level in part.required_skills.items():
        skill = conn.execute("SELECT id FROM Skills WHERE lower(name)=lower(?)", (name.strip(),)).fetchone()
        if skill is None:
            raise ValueError("Unknown skill for the proposed subtask.")
        conn.execute("INSERT INTO Task_Skills(task_id,skill_id,required_level) VALUES(?,?,?)",
                     (child_id, skill["id"], level))
    conn.execute("""INSERT INTO Task_Dependencies(task_id,depends_on_task_id)
                    SELECT ?,depends_on_task_id FROM Task_Dependencies WHERE task_id=?""", (child_id, task["id"]))
    conn.execute("""INSERT INTO Task_Dependencies(task_id,depends_on_task_id)
                    SELECT task_id,? FROM Task_Dependencies WHERE depends_on_task_id=?""", (child_id, task["id"]))
    child = conn.execute("SELECT * FROM Tasks WHERE id=?", (child_id,)).fetchone()
    _apply_assignment(conn, child, part.to_employee_id)
    conn.execute("UPDATE Tasks SET estimated_hours=estimated_hours-?, description=? WHERE id=?",
                 (part.subtask_hours, part.retained_scope, task["id"]))
    conn.execute("UPDATE Employees SET current_workload_hours=max(0,current_workload_hours-?) WHERE id=?",
                 (part.subtask_hours, part.from_employee_id))
    if effort is not None:
        conn.execute("UPDATE Task_Effort SET remaining_hours=remaining_hours-?,updated_at=datetime('now') WHERE task_id=?",
                     (part.subtask_hours, task["id"]))
    return {"child_task_id": child_id, "original_description": task["description"], **raw}


def _apply(conn, rec):
    task = conn.execute("SELECT * FROM Tasks WHERE id=?", (rec["task_id"],)).fetchone()
    action = json.loads(rec["proposed_action_json"])
    code = action["action"]
    if task["status"] == "Completed":
        raise ValueError("The task has already been completed.")
    if code == "SPLIT_TASK" and rec["recommendation_type"] == code:
        return _apply_split(conn, task, action)
    if code == "CHANGE_PRIORITY" and rec["recommendation_type"] == code:
        from agent.problem_solving_contract import ChangePriority

        change = ChangePriority.model_validate(action)
        change.check_scope(task)
        conn.execute("UPDATE Tasks SET priority=? WHERE id=?", (change.new_priority, task["id"]))
        return action
    if code == "ASSIGN" and rec["recommendation_type"] == "ASSIGN_TASK":
        if task["assigned_to"] is not None or task["status"] != "Pending":
            raise ValueError("The task has already been assigned or changed.")
        return _apply_assignment(conn, task, action["employee_id"])
    if code == "REASSIGN" and rec["recommendation_type"] == code:
        if task["assigned_to"] is None or task["assigned_to"] != action["from_employee_id"]:
            raise ValueError("The current assignee changed. Request a fresh recommendation.")
        return _apply_assignment(conn, task, action["to_employee_id"])
    if code == "EXTEND_DEADLINE" and rec["recommendation_type"] == code:
        deadline = date.fromisoformat(action["new_deadline"])
        if deadline <= date.fromisoformat(task["deadline"]) or deadline <= date.today():
            raise ValueError("The new deadline must be later than the current deadline and today.")
        if task["assigned_to"] is not None:
            dated_task = with_effort(conn, task)
            dated_task["deadline"] = deadline.isoformat()
            employee = conn.execute("SELECT * FROM Employees WHERE id=?", (task["assigned_to"],)).fetchone()
            capacity = capacity_profile(conn, employee, dated_task, exclude_task_id=task["id"])
            if capacity["available_hours"] + 1e-6 < required_hours(dated_task):
                raise ValueError("The extended schedule overlaps the assignee's other work. Review the dates or ownership.")
        status = "In Progress" if task["status"] == "Delayed" else task["status"]
        conn.execute("UPDATE Tasks SET deadline=?, status=? WHERE id=?", (deadline.isoformat(), status, task["id"]))
        return {"old_deadline": task["deadline"], "new_deadline": deadline.isoformat()}
    raise ValueError("This recommendation has no supported execution action.")


def decide(recommendation_id, decision, note=""):
    if decision not in {"APPROVED", "REJECTED"}:
        raise ValueError("Invalid manager decision.")
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        rec = conn.execute("SELECT * FROM Agent_Recommendations WHERE id=?", (recommendation_id,)).fetchone()
        if not rec or rec["status"] != "PENDING":
            raise ValueError("This recommendation is missing or already reviewed.")
        if decision == "APPROVED":
            details = _apply(conn, rec)
            conn.execute(
                """INSERT INTO Action_Logs(recommendation_id, task_id, action_type, action_details)
                   VALUES(?,?,?,?)""",
                (recommendation_id, rec["task_id"], rec["recommendation_type"], json.dumps(details)),
            )
            from services.followups import start_followup
            start_followup(conn, recommendation_id, rec["task_id"], details)
        conn.execute("UPDATE Agent_Recommendations SET status=? WHERE id=?", (decision, recommendation_id))
        conn.execute(
            "INSERT INTO Approval_Logs(recommendation_id, decision, manager_note) VALUES(?,?,?)",
            (recommendation_id, decision, note.strip() or None),
        )
