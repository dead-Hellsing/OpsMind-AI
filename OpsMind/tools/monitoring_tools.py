"""
OpsMind AI — Monitoring & Risk Detection Tools
================================================
Performs deterministic schedule analysis, expected progress calculation,
and delay risk assessment.

Progress Model & Assumptions:
  - Linear Timeline Model: Tasks are assumed to progress linearly between
    `start_date` and `deadline`.
  - Expected Progress Formula:
      If today < start_date: expected = 0.0%
      If today >= deadline: expected = 100.0%
      Else: expected = ((today - start_date) / (deadline - start_date)) * 100.0
  - Risk Thresholds:
      - Actual Delay (Critical): today > deadline AND actual_progress < 100%
      - High Risk: progress_gap (expected - actual) > 30%
      - Medium Risk: progress_gap between 10% and 30%
      - Low Risk: progress_gap <= 10%
      - Insufficient Info: start_date or deadline is missing
"""

from typing import Dict, Any, Optional
from datetime import date, datetime
from langchain_core.tools import tool
from database.repositories import get_task_repository
from agent.schedule import expected_progress_for_task, assess_task_risk


@tool
def calculate_expected_progress(task_id: int) -> Dict[str, Any]:
    """
    Calculate the mathematically expected progress of a task based on schedule dates.

    Assumptions:
      Uses standard linear progression between start_date and deadline relative to today.

    Returns:
      Dict with task_id, expected_progress (0.0 to 100.0 or None if insufficient info),
      days_elapsed, total_days, days_remaining, and formula documentation.
    """
    try:
        task_id = int(task_id)
    except (ValueError, TypeError):
        return {"error": "task_id must be an integer."}

    task_repo = get_task_repository()
    task = task_repo.get_by_id(task_id)
    if not task:
        return {"error": f"Task {task_id} not found."}

    return expected_progress_for_task(task)


@tool
def detect_delay_risk(task_id: int) -> Dict[str, Any]:
    """
    Compare actual task progress with scheduled progress to detect delay risks.

    Returns:
      Dict with task_id, actual_progress, expected_progress, progress_gap,
      risk_level (Low, Medium, High, Critical), risk_status (On_Track,
      Potential_Delay, Actual_Delay, Insufficient_Information),
      and supporting_evidence list.
    """
    try:
        task_id = int(task_id)
    except (ValueError, TypeError):
        return {"error": "task_id must be an integer."}

    task_repo = get_task_repository()
    task = task_repo.get_by_id(task_id)
    if not task:
        return {"error": f"Task {task_id} not found."}

    return assess_task_risk(task)
