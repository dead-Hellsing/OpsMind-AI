"""
OpsMind AI — Task Information Tools
=====================================
Retrieves task details from the data repository.
Enforces read-only behavior and data validation.
"""

from typing import Dict, Any, Optional
from langchain_core.tools import tool
from database.repositories import get_task_repository


def _fetch_task_dict(task_id: int) -> Dict[str, Any]:
    """Helper to fetch raw task dict with validation."""
    if not isinstance(task_id, int):
        try:
            task_id = int(task_id)
        except (ValueError, TypeError):
            return {"error": f"Invalid task_id: '{task_id}'. Must be an integer."}

    repo = get_task_repository()
    task = repo.get_by_id(task_id)
    if not task:
        return {"error": f"Task with ID {task_id} not found in database."}

    return {
        "task_id": task.get("id", task_id),
        "title": task.get("title", "Untitled Task"),
        "description": task.get("description", ""),
        "required_skills": task.get("required_skills", []),
        "estimated_hours": float(task.get("estimated_hours", 0.0)),
        "remaining_hours": task.get("remaining_hours"),
        "deadline": task.get("deadline"),
        "start_date": task.get("start_date"),
        "priority": task.get("priority", "Medium"),
        "status": task.get("status", "not_started"),
        "current_progress": float(task.get("progress_pct", 0.0)),
        "assigned_to": task.get("assigned_to"),
    }


@tool
def get_task_details(task_id: int) -> Dict[str, Any]:
    """
    Retrieve comprehensive details for a specific task by its ID.

    Returns:
      Dict with task_id, title, description, required_skills, estimated_hours,
      deadline, start_date, priority, status, current_progress, assigned_to.
    """
    return _fetch_task_dict(task_id)
