import csv
import json
from pathlib import Path

try:
    from database.db import get_connection, init_db
except ImportError:
    from db import get_connection, init_db

CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "dataset.csv"


def _get_or_create_skill(cur, skill_name: str) -> int:
    row = cur.execute("SELECT id FROM Skills WHERE name = ?", (skill_name,)).fetchone()
    if row:
        return row["id"]
    cur.execute("INSERT INTO Skills (name) VALUES (?)", (skill_name,))
    return cur.lastrowid


def _parse_skills(skills_str: str) -> list[tuple[str, int]]:
    if not skills_str:
        return []
    parsed = []
    for item in skills_str.split("|"):
        name, level = item.strip().split(":")
        parsed.append((name.strip(), int(level)))
    return parsed


def seed_from_csv(*, reset: bool = False) -> None:
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Dataset file not found at: {CSV_PATH}")

    init_db()
    with get_connection() as conn:
        cur = conn.cursor()
        conn.execute("BEGIN IMMEDIATE")
        if not reset and any(conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
                             for table in ("Employees", "Projects", "Skills")):
            raise ValueError("Database already contains data. Use a separate DATABASE_PATH or explicitly request reset.")

        # تنظيف الجداول بالترتيب العكسي للعلاقات
        tables = [
            "Action_Logs",
            "Approval_Logs",
            "Agent_Recommendations",
            "Progress_History",
            "Task_Dependencies",
            "Task_Skills",
            "Tasks",
            "Projects",
            "Employee_Skills",
            "Skills",
            "Employees",
        ]
        for table in tables:
            cur.execute(f"DELETE FROM {table};")
            cur.execute(f"DELETE FROM sqlite_sequence WHERE name='{table}';")

        with open(CSV_PATH, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rtype = row["record_type"].strip()

                if rtype == "EMPLOYEE":
                    emp_id = int(row["id"])
                    cur.execute(
                        """
                        INSERT INTO Employees (id, name, role, max_capacity_hours, current_workload_hours, status)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            emp_id,
                            row["name_or_title"],
                            row["role_or_priority"],
                            float(row["capacity_or_hours"]),
                            float(row["workload_or_progress"]),
                            row["status"],
                        ),
                    )
                    for skill_name, level in _parse_skills(row["skills_spec"]):
                        skill_id = _get_or_create_skill(cur, skill_name)
                        cur.execute(
                            "INSERT INTO Employee_Skills VALUES (?, ?, ?)",
                            (emp_id, skill_id, level),
                        )

                elif rtype == "PROJECT":
                    cur.execute(
                        """
                        INSERT INTO Projects (id, name, description, start_date, end_date, status)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            int(row["id"]),
                            row["name_or_title"],
                            row["notes"],
                            row["start_date"],
                            row["end_or_deadline"],
                            row["status"],
                        ),
                    )

                elif rtype == "TASK":
                    task_id = int(row["id"])
                    assigned_to = int(row["assigned_to"]) if row["assigned_to"] else None
                    cur.execute(
                        """
                        INSERT INTO Tasks (id, project_id, assigned_to, title, description, priority, estimated_hours, start_date, deadline, progress_percent, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            task_id,
                            int(row["parent_id"]),
                            assigned_to,
                            row["name_or_title"],
                            row["notes"],
                            row["role_or_priority"],
                            float(row["capacity_or_hours"]),
                            row["start_date"],
                            row["end_or_deadline"],
                            float(row["workload_or_progress"]),
                            row["status"],
                        ),
                    )
                    for skill_name, req_level in _parse_skills(row["skills_spec"]):
                        skill_id = _get_or_create_skill(cur, skill_name)
                        cur.execute(
                            "INSERT INTO Task_Skills VALUES (?, ?, ?)",
                            (task_id, skill_id, req_level),
                        )

                elif rtype == "DEPENDENCY":
                    cur.execute(
                        "INSERT INTO Task_Dependencies (task_id, depends_on_task_id) VALUES (?, ?)",
                        (int(row["name_or_title"]), int(row["parent_id"])),
                    )

                elif rtype == "HISTORY":
                    cur.execute(
                        """
                        INSERT INTO Progress_History (task_id, progress_percent, expected_percent, blocker_note, recorded_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            int(row["name_or_title"]),
                            float(row["workload_or_progress"]),
                            float(row["status"]) if row["status"] else None,
                            row["notes"] or None,
                            row["end_or_deadline"],
                        ),
                    )

        # إضافة توصية تجريبية جاهزة للمراجعة في الواجهة
        sample_action = json.dumps({"action": "REASSIGN", "from_employee_id": 2, "to_employee_id": 1})
        cur.execute(
            """
            INSERT INTO Agent_Recommendations (id, agent_name, task_id, recommendation_type, diagnosis_summary, proposed_action_json, reasoning, confidence_score, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                1,
                "Problem-Solving Agent",
                1,
                "REASSIGN",
                "Employee Overload: Omar is at 90% capacity and task progress is 45% behind schedule.",
                sample_action,
                "نقل المهمة إلى Ahmed (50% workload ويمتلك خبرة SQL مستوى 4) سيعيد المهمة للجدول الزمني ويفك تعطيل مهمة User Profile API.",
                0.88,
                "PENDING",
            ),
        )

        conn.commit()
    print(f"[OK] Database populated successfully from: {CSV_PATH}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Load the bundled OpsMind demo dataset.")
    parser.add_argument("--reset", action="store_true", help="Replace all records in the selected database.")
    args = parser.parse_args()
    init_db()
    with get_connection() as conn:
        has_data = any(conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
                       for table in ("Employees", "Projects", "Skills"))
    if has_data and not args.reset:
        parser.error("Database already contains data. Use a separate DATABASE_PATH for the demo, or pass --reset to replace it.")
    seed_from_csv(reset=args.reset)
