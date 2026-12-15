"""
OpsMind AI — Employee Information Tools
=========================================
Retrieves employee profiles, skills, and current workloads from the repository.
"""

from typing import List, Dict, Any
from langchain_core.tools import tool
from database.repositories import get_employee_repository, get_task_repository


@tool
def get_employees() -> List[Dict[str, Any]]:
    """
    Retrieve all employee records including ID, name, role, availability, and weekly capacity.

    Use this tool in planning to discover available candidates for a task.
    """
    repo = get_employee_repository()
    employees = repo.get_all()
    results = []
    for emp in employees:
        results.append({
            "employee_id": emp.get("id"),
            "name": emp.get("name"),
            "role": emp.get("role", "Staff"),
            "availability": emp.get("availability", "unknown"),
            "weekly_capacity": float(emp.get("weekly_capacity", 40.0)),
            "skills_count": len(emp.get("skills", [])),
        })
    return results


@tool
def get_employee_skills(employee_id: int) -> Dict[str, Any]:
    """
    Retrieve the verified skill list and proficiency ratings for a specific employee.

    Parameters:
      employee_id: Integer ID of the employee.

    Returns:
      Dict with employee_id, skills list, and proficiencies dict (e.g. {"Python": "Expert"}).
    """
    if not isinstance(employee_id, int):
        try:
            employee_id = int(employee_id)
        except (ValueError, TypeError):
            return {"error": f"Invalid employee_id: '{employee_id}'. Must be an integer."}

    repo = get_employee_repository()
    emp = repo.get_by_id(employee_id)
    if not emp:
        return {"error": f"Employee with ID {employee_id} not found."}

    skill_data = repo.get_skills(employee_id)
    return {
        "employee_id": employee_id,
        "name": emp.get("name"),
        "skills": skill_data.get("skills", []),
        "proficiencies": skill_data.get("proficiencies", {})
    }


@tool
def get_employee_tasks(employee_id: int) -> List[Dict[str, Any]]:
    """
    Retrieve all active (in-progress or pending) tasks currently assigned to an employee.

    Parameters:
      employee_id: Integer ID of the employee.

    Returns:
      List of assigned tasks with id, title, status, estimated_hours, and deadline.
    """
    if not isinstance(employee_id, int):
        try:
            employee_id = int(employee_id)
        except (ValueError, TypeError):
            return [{"error": f"Invalid employee_id: '{employee_id}'"}]

    task_repo = get_task_repository()
    assigned = task_repo.get_by_assignee(employee_id)
    return [
        {
            "task_id": t.get("id"),
            "title": t.get("title"),
            "status": t.get("status"),
            "estimated_hours": float(t.get("estimated_hours", 0.0)),
            "deadline": t.get("deadline"),
            "progress_pct": t.get("progress_pct", 0)
        }
        for t in assigned
    ]
