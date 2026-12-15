"""
OpsMind AI — Planning Calculation Tools
=========================================
Performs deterministic mathematical and compatibility calculations for task planning:
  - Skill matching with proficiencies
  - Workload and capacity analysis
  - Employee availability verification

All math is performed here in pure Python, never by LLM hallucination.
"""

from typing import Dict, Any, List, Optional
from langchain_core.tools import tool
from database.repositories import get_task_repository, get_employee_repository


@tool
def calculate_skill_match(task_id: int, employee_id: int) -> Dict[str, Any]:
    """
    Compare a task's required skills against an employee's verified skills.

    Returns:
      Dict with task_id, employee_id, matching_skills, missing_skills,
      match_percentage (0.0 to 100.0), proficiencies for matching skills,
      and is_compatible boolean.
    """
    try:
        task_id = int(task_id)
        employee_id = int(employee_id)
    except (ValueError, TypeError):
        return {"error": "task_id and employee_id must be valid integers."}

    task_repo = get_task_repository()
    emp_repo = get_employee_repository()

    task = task_repo.get_by_id(task_id)
    if not task:
        return {"error": f"Task {task_id} not found."}

    emp = emp_repo.get_by_id(employee_id)
    if not emp:
        return {"error": f"Employee {employee_id} not found."}

    required_skills = task.get("required_skills", [])
    emp_skill_data = emp_repo.get_skills(employee_id)
    emp_skills = emp_skill_data.get("skills", [])
    proficiencies = emp_skill_data.get("proficiencies", {})

    if not required_skills:
        # Task has no skill requirements specified -> Insufficient information flag
        return {
            "task_id": task_id,
            "employee_id": employee_id,
            "matching_skills": [],
            "missing_skills": [],
            "match_percentage": 0.0,
            "proficiencies": {},
            "is_compatible": True,
            "warning": "Task specifies no required skills (insufficient requirement data)."
        }

    # Case-insensitive comparison
    emp_skill_map = {s.strip().lower(): s.strip() for s in emp_skills}
    matching = []
    missing = []

    required_levels = task.get("required_skill_levels", {})
    for req in required_skills:
        req_norm = req.strip().lower()
        skill = emp_skill_map.get(req_norm)
        if skill and (req not in required_levels or proficiencies.get(skill, 0) >= required_levels[req]):
            matching.append(skill)
        else:
            missing.append(req.strip())

    total_req = len(required_skills)
    match_pct = round((len(matching) / total_req) * 100.0, 1) if total_req > 0 else 0.0

    # Collect proficiency for matching skills
    matched_proficiencies = {
        skill: proficiencies.get(skill, "Not Rated")
        for skill in matching
    }

    return {
        "task_id": task_id,
        "employee_id": employee_id,
        "employee_name": emp.get("name"),
        "matching_skills": matching,
        "missing_skills": missing,
        "match_percentage": match_pct,
        "proficiencies": matched_proficiencies,
        "is_compatible": len(missing) == 0,
    }


@tool
def calculate_workload(employee_id: int, task_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Calculate an employee's current workload, assigned hours, and remaining capacity.

    Returns:
      Dict with employee_id, assigned_hours, weekly_capacity, remaining_capacity,
      workload_percentage, status (available, balanced, overloaded), and active_tasks_count.
    """
    try:
        employee_id = int(employee_id)
    except (ValueError, TypeError):
        return {"error": "employee_id must be an integer."}

    emp_repo = get_employee_repository()
    task_repo = get_task_repository()

    emp = emp_repo.get_by_id(employee_id)
    if not emp:
        return {"error": f"Employee {employee_id} not found."}

    weekly_capacity = float(emp.get("weekly_capacity", 40.0))
    if weekly_capacity <= 0:
        return {
            "employee_id": employee_id,
            "error": "Employee weekly capacity is zero or undefined."
        }

    # Either read cached assigned_hours or sum up assigned active tasks
    active_tasks = task_repo.get_by_assignee(employee_id)
    if "current_workload_hours" in emp:
        assigned_hours = float(emp["current_workload_hours"])
    elif active_tasks:
        assigned_hours = sum(float(t.get("estimated_hours", 0.0)) for t in active_tasks)
    else:
        assigned_hours = float(emp.get("assigned_hours", 0.0))

    remaining = round(weekly_capacity - assigned_hours, 1)
    workload_pct = round((assigned_hours / weekly_capacity) * 100.0, 1)
    profile = None
    if "current_workload_hours" in emp:
        from database.db import get_connection
        from services.capacity import capacity_profile, recovery_window, with_effort
        from datetime import date
        with get_connection() as conn:
            if task_id is not None:
                row = conn.execute("SELECT * FROM Tasks WHERE id=?", (task_id,)).fetchone()
                if row is None:
                    return {"error": "Task not found."}
                task = with_effort(conn, row)
            else:
                days = recovery_window(date.today())
                task = {"id": -1, "start_date": days[0].isoformat(), "deadline": days[-1].isoformat(), "estimated_hours": 0}
            profile = capacity_profile(conn, emp, task, exclude_task_id=task["id"])
        assigned_hours = profile["scheduled_workload_hours"]
        remaining = profile["available_hours"]
        workload_pct = profile["workload_percent"]

    if workload_pct >= 90.0:
        status = "overloaded"
    elif workload_pct >= 75.0:
        status = "busy"
    elif workload_pct >= 50.0:
        status = "balanced"
    else:
        status = "available"

    return {
        "employee_id": employee_id,
        "employee_name": emp.get("name"),
        "assigned_hours": assigned_hours,
        "weekly_capacity": weekly_capacity,
        "remaining_capacity": remaining,
        "workload_percentage": workload_pct,
        "status": status,
        "active_tasks_count": len(active_tasks),
        "employee_active": emp.get("availability") == "available",
        "capacity_window": profile,
    }


@tool
def check_availability(employee_id: int, required_hours: Optional[float] = None, task_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Verify whether an employee has adequate remaining capacity to take on a task.

    Parameters:
      employee_id: Integer ID of employee.
      required_hours: Optional float for estimated task hours. If None, checks general availability.

    Returns:
      Dict with is_available, can_take_task, remaining_hours, status, and explanatory reason.
    """
    try:
        employee_id = int(employee_id)
        if required_hours is not None:
            required_hours = float(required_hours)
    except (ValueError, TypeError):
        return {"error": "Invalid arguments. employee_id must be int, required_hours numeric."}

    workload = calculate_workload.invoke({"employee_id": employee_id, "task_id": task_id})
    if "error" in workload:
        return workload

    rem = workload["remaining_capacity"]
    status = workload["status"]
    if workload.get("capacity_window") is not None:
        from services.capacity import required_hours as effort_hours, with_effort
        from database.db import get_connection
        if task_id is not None:
            with get_connection() as conn:
                task = with_effort(conn, conn.execute("SELECT * FROM Tasks WHERE id=?", (task_id,)).fetchone())
                required_hours = effort_hours(task)
        active = workload.get("employee_active", False)
        can_fit = active and rem > 0 and (required_hours is None or rem + 1e-6 >= required_hours)
        return {"employee_id": employee_id, "employee_name": workload["employee_name"],
                "is_available": active and rem > 0, "can_take_task": can_fit, "remaining_hours": rem,
                "requested_hours": required_hours, "status": status, "capacity_window": workload["capacity_window"],
                "reason": "Dated capacity fits the requested effort." if can_fit else "Insufficient dated capacity or inactive employee."}

    if status == "overloaded":
        return {
            "employee_id": employee_id,
            "employee_name": workload["employee_name"],
            "is_available": False,
            "can_take_task": False,
            "remaining_hours": rem,
            "requested_hours": required_hours,
            "status": status,
            "reason": f"Employee is overloaded ({workload['workload_percentage']}% workload). Cannot take new tasks.",
        }

    if required_hours is not None and required_hours > 0:
        can_fit = rem >= required_hours
        reason = (
            f"Employee has {rem}h available; task requires {required_hours}h. Fits capacity."
            if can_fit
            else f"Task requires {required_hours}h, but employee only has {rem}h available."
        )
        return {
            "employee_id": employee_id,
            "employee_name": workload["employee_name"],
            "is_available": rem > 0,
            "can_take_task": can_fit,
            "remaining_hours": rem,
            "requested_hours": required_hours,
            "status": status,
            "reason": reason,
        }

    return {
        "employee_id": employee_id,
        "employee_name": workload["employee_name"],
        "is_available": rem > 0,
        "can_take_task": rem > 0,
        "remaining_hours": rem,
        "requested_hours": None,
        "status": status,
        "reason": f"Employee has {rem}h remaining capacity and is currently {status}.",
    }
