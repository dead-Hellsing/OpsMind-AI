import json
from typing import Any, Optional

try:
    from database.db import get_connection
except ImportError:
    from db import get_connection


# =========================================================
# 1. دوال الـ Operations Agent (التخطيط والمراقبة)
# =========================================================

def get_available_employees_with_skills() -> list[dict[str, Any]]:
    """
    تجيب كل الموظفين النشطين (Active) مع حساب الساعات المتاحة لكل موظف
    وقائمة مهاراته ومستواه في كل مهارة.
    """
    with get_connection() as conn:
        employees = conn.execute(
            """
            SELECT id, name, role, max_capacity_hours, current_workload_hours,
                   (max_capacity_hours - current_workload_hours) AS available_hours,
                   ROUND((current_workload_hours * 100.0) / max_capacity_hours, 1) AS workload_percent
            FROM Employees
            WHERE status = 'Active'
            """
        ).fetchall()

        result = []
        for emp in employees:
            emp_dict = dict(emp)
            skills = conn.execute(
                """
                SELECT s.name AS skill_name, es.proficiency_level
                FROM Employee_Skills es
                JOIN Skills s ON es.skill_id = s.id
                WHERE es.employee_id = ?
                """,
                (emp_dict["id"],),
            ).fetchall()
            emp_dict["skills"] = {row["skill_name"]: row["proficiency_level"] for row in skills}
            result.append(emp_dict)

        return result


def get_unassigned_tasks() -> list[dict[str, Any]]:
    """تجيب المهام الجديدة اللي لسه متوزعتش على موظف ومعاها المهارات المطلوبة."""
    with get_connection() as conn:
        tasks = conn.execute(
            """
            SELECT t.*, p.name AS project_name
            FROM Tasks t
            JOIN Projects p ON t.project_id = p.id
            WHERE t.assigned_to IS NULL AND t.status = 'Pending'
            """
        ).fetchall()

        result = []
        for task in tasks:
            task_dict = dict(task)
            req_skills = conn.execute(
                """
                SELECT s.name AS skill_name, ts.required_level
                FROM Task_Skills ts
                JOIN Skills s ON ts.skill_id = s.id
                WHERE ts.task_id = ?
                """,
                (task_dict["id"],),
            ).fetchall()
            task_dict["required_skills"] = {
                row["skill_name"]: row["required_level"] for row in req_skills
            }
            result.append(task_dict)

        return result


def get_active_tasks_for_monitoring() -> list[dict[str, Any]]:
    """تجيب كل المهام الجارية أو المتأخرة عشان الـ Operations Agent يراقبها."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT t.*, p.name AS project_name, e.name AS employee_name
            FROM Tasks t
            JOIN Projects p ON t.project_id = p.id
            LEFT JOIN Employees e ON t.assigned_to = e.id
            WHERE t.status IN ('In Progress', 'Delayed', 'Blocked')
            """
        ).fetchall()
        return [dict(row) for row in rows]


# =========================================================
# 2. دوال الـ Problem-Solving Agent (التشخيص واقتراح الحلول)
# =========================================================

def get_task_full_context(task_id: int) -> Optional[dict[str, Any]]:
    """
    تجيب الملف الكامل لمهمة معينة عشان الـ Problem-Solving Agent يحلل سبب التأخير:
    - بيانات المهمة والمهارات المطلوبة
    - بيانات الموظف المسؤول ومهاراته وعدد مهامه النشطة الأخرى
    - سجل التقدم التاريخي (Progress_History)
    - المهام اللي بتعتمد عليها (Dependencies) وحالتها
    """
    with get_connection() as conn:
        task_row = conn.execute(
            """
            SELECT t.*, p.name AS project_name
            FROM Tasks t
            JOIN Projects p ON t.project_id = p.id
            WHERE t.id = ?
            """,
            (task_id,),
        ).fetchone()

        if not task_row:
            return None

        context: dict[str, Any] = {"task": dict(task_row)}
        from services.capacity import with_effort, capacity_profile
        context["task"] = with_effort(conn, context["task"])

        # المهارات المطلوبة للمهمة
        req_skills = conn.execute(
            """
            SELECT s.name AS skill_name, ts.required_level
            FROM Task_Skills ts
            JOIN Skills s ON ts.skill_id = s.id
            WHERE ts.task_id = ?
            """,
            (task_id,),
        ).fetchall()
        context["task"]["required_skills"] = {
            row["skill_name"]: row["required_level"] for row in req_skills
        }

        # بيانات الموظف المسؤول (لو موجود)
        emp_id = context["task"]["assigned_to"]
        if emp_id:
            emp_row = conn.execute(
                """
                SELECT id, name, role, max_capacity_hours, current_workload_hours,
                       ROUND((current_workload_hours * 100.0) / max_capacity_hours, 1) AS workload_percent
                FROM Employees WHERE id = ?
                """,
                (emp_id,),
            ).fetchone()
            emp_data = dict(emp_row)

            emp_skills = conn.execute(
                """
                SELECT s.name AS skill_name, es.proficiency_level
                FROM Employee_Skills es
                JOIN Skills s ON es.skill_id = s.id
                WHERE es.employee_id = ?
                """,
                (emp_id,),
            ).fetchall()
            emp_data["skills"] = {row["skill_name"]: row["proficiency_level"] for row in emp_skills}

            active_count = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM Tasks
                WHERE assigned_to = ? AND id != ? AND status IN ('In Progress', 'Delayed', 'Blocked')
                """,
                (emp_id, task_id),
            ).fetchone()["cnt"]
            emp_data["active_tasks_count"] = active_count
            capacity_employee = dict(conn.execute("SELECT * FROM Employees WHERE id=?", (emp_id,)).fetchone())
            emp_data.update(capacity_profile(conn, capacity_employee, context["task"]))
            context["assigned_employee"] = emp_data
        else:
            context["assigned_employee"] = None

        # سجل التقدم التاريخي
        history_rows = conn.execute(
            """
            SELECT progress_percent, expected_percent, blocker_note, recorded_at
            FROM Progress_History
            WHERE task_id = ?
            ORDER BY recorded_at ASC
            """,
            (task_id,),
        ).fetchall()
        context["progress_history"] = [dict(r) for r in history_rows]

        # الاعتماديات (المهام السابقة اللي لازم تخلص الأول)
        dep_rows = conn.execute(
            """
            SELECT t.id AS dependency_task_id, t.title, t.status, t.progress_percent, t.deadline
            FROM Task_Dependencies td
            JOIN Tasks t ON td.depends_on_task_id = t.id
            WHERE td.task_id = ?
            """,
            (task_id,),
        ).fetchall()
        context["dependencies"] = [dict(r) for r in dep_rows]

        return context


# =========================================================
# 3. دوال توصيات الـ Agents وموافقات المدير
# =========================================================

def save_agent_recommendation(
    agent_name: str,
    task_id: int,
    recommendation_type: str,
    proposed_action: dict[str, Any],
    reasoning: str,
    diagnosis_summary: Optional[str] = None,
    confidence_score: Optional[float] = None,
) -> int:
    """حفظ توصية جديدة من أي Agent وإرجاع رقم التوصية (ID)."""
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO Agent_Recommendations
            (agent_name, task_id, recommendation_type, diagnosis_summary, proposed_action_json, reasoning, confidence_score, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING')
            """,
            (
                agent_name,
                task_id,
                recommendation_type,
                diagnosis_summary,
                json.dumps(proposed_action, ensure_ascii=False),
                reasoning,
                confidence_score,
            ),
        )
        conn.commit()
        return cur.lastrowid


def get_pending_recommendations() -> list[dict[str, Any]]:
    """تجيب كل التوصيات اللي مستنية موافقة المدير."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT ar.*, t.title AS task_title, p.name AS project_name
            FROM Agent_Recommendations ar
            JOIN Tasks t ON ar.task_id = t.id
            JOIN Projects p ON t.project_id = p.id
            WHERE ar.status = 'PENDING'
            ORDER BY ar.created_at DESC
            """
        ).fetchall()

        results = []
        for row in rows:
            item = dict(row)
            item["proposed_action"] = json.loads(item["proposed_action_json"])
            results.append(item)
        return results


def record_manager_decision(
    recommendation_id: int, decision: str, manager_note: Optional[str] = None
) -> None:
    """تسجيل موافقة أو رفض المدير وتحديث حالة التوصية في Transaction واحدة."""
    if decision not in ("APPROVED", "REJECTED"):
        raise ValueError("Decision must be 'APPROVED' or 'REJECTED'")

    with get_connection() as conn:
        conn.execute(
            "UPDATE Agent_Recommendations SET status = ? WHERE id = ?",
            (decision, recommendation_id),
        )
        conn.execute(
            """
            INSERT INTO Approval_Logs (recommendation_id, decision, manager_note)
            VALUES (?, ?, ?)
            """,
            (recommendation_id, decision, manager_note),
        )
        conn.commit()


# =========================================================
# 4. دوال التحديث الأساسية (Tasks & Progress)
# =========================================================

def assign_task_to_employee(task_id: int, employee_id: int) -> None:
    """إسناد مهمة لموظف وتحديث ساعات عمله الحالية تلقائيًا."""
    with get_connection() as conn:
        task = conn.execute("SELECT estimated_hours FROM Tasks WHERE id = ?", (task_id,)).fetchone()
        if not task:
            raise ValueError(f"Task {task_id} not found")

        conn.execute(
            "UPDATE Tasks SET assigned_to = ?, status = 'In Progress' WHERE id = ?",
            (employee_id, task_id),
        )
        conn.execute(
            "UPDATE Employees SET current_workload_hours = current_workload_hours + ? WHERE id = ?",
            (task["estimated_hours"], employee_id),
        )
        conn.commit()


def log_task_progress(
    task_id: int,
    progress_percent: float,
    expected_percent: Optional[float] = None,
    blocker_note: Optional[str] = None,
) -> None:
    """تحديث نسبة إنجاز المهمة وإضافة سطر جديد في جدول Progress_History."""
    new_status = "Completed" if progress_percent >= 100.0 else "In Progress"
    with get_connection() as conn:
        conn.execute(
            "UPDATE Tasks SET progress_percent = ?, status = ? WHERE id = ?",
            (progress_percent, new_status, task_id),
        )
        conn.execute(
            """
            INSERT INTO Progress_History (task_id, progress_percent, expected_percent, blocker_note)
            VALUES (?, ?, ?, ?)
            """,
            (task_id, progress_percent, expected_percent, blocker_note),
        )
        conn.commit()


# =========================================================
# 5. دوال سجل الإجراءات المنفذة (Action Logs)
# =========================================================

def log_executed_action(
    task_id: int,
    action_type: str,
    action_details: dict[str, Any] | str,
    recommendation_id: Optional[int] = None,
) -> int:
    """
    تسجيل الإجراء الفعلي اللي اتنفذ في قاعدة البيانات بعد موافقة المدير.
    مثال action_details: {"old_employee_id": 2, "new_employee_id": 1}
    """
    details_str = (
        json.dumps(action_details, ensure_ascii=False)
        if isinstance(action_details, dict)
        else action_details
    )
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO Action_Logs (recommendation_id, task_id, action_type, action_details)
            VALUES (?, ?, ?, ?)
            """,
            (recommendation_id, task_id, action_type, details_str),
        )
        conn.commit()
        return cur.lastrowid


def get_action_logs(task_id: Optional[int] = None) -> list[dict[str, Any]]:
    """جلب سجل الإجراءات المنفذة (لكل النظام أو لمهمة محددة)."""
    with get_connection() as conn:
        if task_id:
            rows = conn.execute(
                """
                SELECT al.*, t.title AS task_title
                FROM Action_Logs al
                JOIN Tasks t ON al.task_id = t.id
                WHERE al.task_id = ?
                ORDER BY al.executed_at DESC
                """,
                (task_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT al.*, t.title AS task_title
                FROM Action_Logs al
                JOIN Tasks t ON al.task_id = t.id
                ORDER BY al.executed_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]


# =========================================================
# اختبار سريع لكل الدوال
# =========================================================
if __name__ == "__main__":
    print("--- 1. Available Employees ---")
    print(json.dumps(get_available_employees_with_skills(), indent=2, ensure_ascii=False))

    print("\n--- 2. Unassigned Tasks (For Operations Agent) ---")
    print(json.dumps(get_unassigned_tasks(), indent=2, ensure_ascii=False))

    print("\n--- 3. Full Context for Delayed Task #1 (For Problem-Solving Agent) ---")
    print(json.dumps(get_task_full_context(1), indent=2, ensure_ascii=False))
