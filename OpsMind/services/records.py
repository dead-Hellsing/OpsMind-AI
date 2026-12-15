"""Persistent employee, project, and task operations."""
from math import isfinite
from database.db import get_connection
from agent.schedule import assess_task_risk


def list_employees():
    with get_connection() as conn:
        employees = [dict(r) for r in conn.execute("SELECT * FROM Employees ORDER BY id")]
        for employee in employees:
            employee["skills"] = {
                r["name"]: r["proficiency_level"] for r in conn.execute(
                    """SELECT s.name, es.proficiency_level FROM Employee_Skills es
                       JOIN Skills s ON s.id=es.skill_id WHERE es.employee_id=?""", (employee["id"],)
                )
            }
        return employees


def list_projects():
    with get_connection() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM Projects ORDER BY id")]


def list_tasks():
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(
            """SELECT t.*, f.remaining_hours, x.parent_id AS parent_task_id, p.name AS project_name, e.name AS employee_name,
                      EXISTS(SELECT 1 FROM Task_Skills ts WHERE ts.task_id=t.id) AS has_required_skills
               FROM Tasks t JOIN Projects p ON p.id=t.project_id
               LEFT JOIN Task_Effort f ON f.task_id=t.id
               LEFT JOIN Task_Subtasks x ON x.child_id=t.id LEFT JOIN Employees e ON e.id=t.assigned_to ORDER BY t.id"""
        )]


def _replace_skills(conn, table, entity_key, level_key, entity_id, skills):
    seen = set()
    for name, level in skills.items():
        if not isinstance(name, str) or not name.strip() or name.strip().casefold() in seen:
            raise ValueError("Skill names must be nonempty and unique.")
        if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= 5:
            raise ValueError("Skill proficiency must be an integer from 1 to 5.")
        seen.add(name.strip().casefold())
    conn.execute(f"DELETE FROM {table} WHERE {entity_key}=?", (entity_id,))
    for name, proficiency in skills.items():
        name = name.strip()
        skill = conn.execute("SELECT id FROM Skills WHERE lower(name)=lower(?)", (name,)).fetchone()
        skill_id = skill["id"] if skill else conn.execute(
            "INSERT INTO Skills(name) VALUES(?)", (name,)
        ).lastrowid
        conn.execute(
            f"INSERT INTO {table}({entity_key}, skill_id, {level_key}) VALUES(?,?,?)",
            (entity_id, skill_id, proficiency),
        )


def save_employee(employee_id, name, role, capacity, workload, status, skills):
    if not name.strip() or not role.strip():
        raise ValueError("Employee name and role are required.")
    if not isfinite(capacity) or not isfinite(workload) or capacity <= 0 or workload < 0:
        raise ValueError("Capacity must be positive and workload must be nonnegative finite hours.")
    fields = (name.strip(), role.strip(), capacity, workload, status)
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if employee_id is None:
            employee_id = conn.execute(
                """INSERT INTO Employees(name, role, max_capacity_hours, current_workload_hours, status)
                   VALUES(?,?,?,?,?)""", fields
            ).lastrowid
        else:
            if conn.execute("SELECT 1 FROM Employees WHERE id=?", (employee_id,)).fetchone() is None:
                raise ValueError("Employee not found.")
            allocated = conn.execute("SELECT coalesce(sum(estimated_hours),0) FROM Tasks WHERE assigned_to=? AND status!='Completed'",
                                     (employee_id,)).fetchone()[0]
            if workload + 1e-6 < allocated:
                raise ValueError("Total booked hours cannot be less than this employee's assigned task estimates.")
            conn.execute(
                """UPDATE Employees SET name=?, role=?, max_capacity_hours=?, current_workload_hours=?,
                   status=? WHERE id=?""", (*fields, employee_id)
            )
        _replace_skills(conn, "Employee_Skills", "employee_id", "proficiency_level", employee_id, skills)
    return employee_id


def save_project(project_id, name, description, start, end, status):
    if not name.strip() or end < start:
        raise ValueError("Enter a project name and an end date on or after the start.")
    fields = (name.strip(), description, start.isoformat(), end.isoformat(), status)
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if project_id is None:
            return conn.execute(
                "INSERT INTO Projects(name, description, start_date, end_date, status) VALUES(?,?,?,?,?)", fields
            ).lastrowid
        if status == "Completed" and conn.execute(
            "SELECT 1 FROM Tasks WHERE project_id=? AND status!='Completed' LIMIT 1", (project_id,)
        ).fetchone():
            raise ValueError("Finish the project's tasks before marking the project completed.")
        cursor = conn.execute(
            "UPDATE Projects SET name=?, description=?, start_date=?, end_date=?, status=? WHERE id=?",
            (*fields, project_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Project not found.")
    return project_id


def create_task(project_id, title, description, priority, hours, start, deadline, skills, dependencies):
    if not title.strip() or deadline < start:
        raise ValueError("Enter a task title and a deadline on or after the start.")
    if not isfinite(hours) or hours <= 0:
        raise ValueError("Estimated hours must be positive and finite.")
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        project = conn.execute("SELECT status FROM Projects WHERE id=?", (project_id,)).fetchone()
        if project and project["status"] == "Completed":
            raise ValueError("Reopen the project before adding tasks.")
        task_id = conn.execute(
            """INSERT INTO Tasks(project_id, title, description, priority, estimated_hours, start_date, deadline)
               VALUES(?,?,?,?,?,?,?)""",
            (project_id, title.strip(), description, priority, hours, start.isoformat(), deadline.isoformat()),
        ).lastrowid
        _replace_skills(conn, "Task_Skills", "task_id", "required_level", task_id, skills)
        conn.executemany(
            "INSERT INTO Task_Dependencies(task_id, depends_on_task_id) VALUES(?,?)",
            [(task_id, dependency_id) for dependency_id in dependencies],
        )
    return task_id


def record_progress(task_id, progress, note, remaining_hours=None):
    if not isfinite(progress) or not 0 <= progress <= 100:
        raise ValueError("Progress must be between 0 and 100.")
    if remaining_hours is not None and (not isfinite(remaining_hours) or remaining_hours < 0
                                      or (progress < 100 and remaining_hours == 0)
                                      or (progress == 100 and remaining_hours != 0)):
        raise ValueError("Report positive remaining hours for unfinished work, or zero for completed work.")
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM Tasks WHERE id=?", (task_id,)).fetchone()
        if not row or row["assigned_to"] is None or row["status"] == "Completed":
            raise ValueError("Select an assigned, unfinished task.")
        blocked = conn.execute(
            """SELECT 1 FROM Task_Dependencies d JOIN Tasks t ON t.id=d.depends_on_task_id
               WHERE d.task_id=? AND t.status!='Completed' LIMIT 1""", (task_id,)
        ).fetchone() is not None
        if blocked and progress == 100:
            raise ValueError("Finish the prerequisites before completing this task.")
        task = dict(row)
        task.update(progress_percent=progress, status="Blocked" if blocked else "In Progress")
        report = assess_task_risk(task, blocked_dependencies=blocked)
        status = "Completed" if progress == 100 else (
            "Blocked" if blocked else "Delayed" if report["risk_status"] == "Actual_Delay" else "In Progress"
        )
        conn.execute("UPDATE Tasks SET progress_percent=?, status=? WHERE id=?", (progress, status, task_id))
        if remaining_hours is not None or status == "Completed":
            conn.execute("""INSERT INTO Task_Effort(task_id,remaining_hours) VALUES(?,?)
                ON CONFLICT(task_id) DO UPDATE SET remaining_hours=excluded.remaining_hours,updated_at=datetime('now')""",
                         (task_id, 0 if status == "Completed" else remaining_hours))
        conn.execute(
            """INSERT INTO Progress_History(task_id, progress_percent, expected_percent, blocker_note)
               VALUES(?,?,?,?)""", (task_id, progress, report["expected_progress"], note.strip() or None)
        )
        if status == "Completed":
            conn.execute(
                "UPDATE Employees SET current_workload_hours=max(0,current_workload_hours-?) WHERE id=?",
                (row["estimated_hours"], row["assigned_to"]),
            )
            conn.execute(
                """UPDATE Tasks SET status='In Progress' WHERE status='Blocked' AND assigned_to IS NOT NULL
                   AND id IN (SELECT task_id FROM Task_Dependencies WHERE depends_on_task_id=?)
                   AND NOT EXISTS (SELECT 1 FROM Task_Dependencies d JOIN Tasks prerequisite
                       ON prerequisite.id=d.depends_on_task_id
                       WHERE d.task_id=Tasks.id AND prerequisite.status!='Completed')""", (task_id,)
            )


def update_task_details(task_id, title, description, priority, hours, start, deadline, skills):
    if not title.strip() or deadline < start:
        raise ValueError("Enter a task title and a deadline on or after the start.")
    if not isfinite(hours) or hours <= 0:
        raise ValueError("Estimated hours must be positive and finite.")
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM Tasks WHERE id=?", (task_id,)).fetchone()
        if not row or row["status"] == "Completed":
            raise ValueError("Select an unfinished task.")
        if row["assigned_to"] is not None and hours != row["estimated_hours"]:
            raise ValueError("Allocated hours cannot change after assignment.")
        if row["assigned_to"] is not None:
            from services.capacity import capacity_profile, with_effort, required_hours
            updated = with_effort(conn, row)
            updated.update(start_date=start.isoformat(), deadline=deadline.isoformat())
            employee = conn.execute("SELECT * FROM Employees WHERE id=?", (row["assigned_to"],)).fetchone()
            capacity = capacity_profile(conn, employee, updated, exclude_task_id=task_id)
            if capacity["available_hours"] + 1e-6 < required_hours(updated):
                raise ValueError("These dates exceed the assignee's available capacity. Reassign or adjust the schedule first.")
            levels = {r["name"].casefold(): r["proficiency_level"] for r in conn.execute(
                """SELECT s.name,es.proficiency_level FROM Employee_Skills es JOIN Skills s
                   ON s.id=es.skill_id WHERE es.employee_id=?""", (row["assigned_to"],))}
            if any(levels.get(name.strip().casefold(), 0) < level for name, level in skills.items()):
                raise ValueError("The current assignee does not meet the updated skill requirements.")
        conn.execute(
            """UPDATE Tasks SET title=?, description=?, priority=?, estimated_hours=?, start_date=?, deadline=?
               WHERE id=?""",
            (title.strip(), description, priority, hours, start.isoformat(), deadline.isoformat(), task_id),
        )
        _replace_skills(conn, "Task_Skills", "task_id", "required_level", task_id, skills)


def delete_unused_record(kind, record_id):
    table, blockers = {
        "employee": ("Employees", [("Tasks", "assigned_to")]),
        "project": ("Projects", [("Tasks", "project_id")]),
        "task": ("Tasks", [
            ("Task_Dependencies", "depends_on_task_id"),
            ("Progress_History", "task_id"),
            ("Agent_Recommendations", "task_id"),
            ("Action_Logs", "task_id"),
        ]),
    }[kind]
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        for dependent, key in blockers:
            if conn.execute(f"SELECT 1 FROM {dependent} WHERE {key}=? LIMIT 1", (record_id,)).fetchone():
                raise ValueError("This record is referenced by operational data or history.")
        if kind == "task":
            task = conn.execute("SELECT assigned_to FROM Tasks WHERE id=?", (record_id,)).fetchone()
            if task and task["assigned_to"] is not None:
                raise ValueError("An assigned task cannot be deleted.")
        conn.execute(f"DELETE FROM {table} WHERE id=?", (record_id,))
