"""Schedule calculations shared by the application and Operations Agent tools."""
from datetime import date, datetime
from typing import Optional
from agent.schemas import RiskLevel, RiskStatus


def _parse_date(date_str: Optional[str]) -> Optional[date]:
    """Helper to parse ISO format date string."""
    if not date_str:
        return None
    try:
        # Handle datetime or plain date
        if "T" in date_str:
            return datetime.fromisoformat(date_str).date()
        return date.fromisoformat(date_str)
    except Exception:
        return None


def expected_progress_for_task(task, today=None):
    task_id = task["id"]
    start_date = _parse_date(task.get("start_date"))
    deadline = _parse_date(task.get("deadline"))
    today = today or date.today()

    if not start_date or not deadline:
        return {
            "task_id": task_id,
            "expected_progress": None,
            "status": "insufficient_information",
            "reason": "Task lacks valid start_date or deadline. Cannot calculate expected progress.",
        }

    total_duration = (deadline - start_date).days
    if total_duration <= 0:
        # 1-day task or same-day deadline
        total_duration = 1

    elapsed = (today - start_date).days
    remaining = (deadline - today).days

    if today < start_date:
        expected = 0.0
    elif today >= deadline:
        expected = 100.0
    else:
        expected = round((elapsed / total_duration) * 100.0, 1)

    return {
        "task_id": task_id,
        "expected_progress": expected,
        "today": today.isoformat(),
        "start_date": start_date.isoformat(),
        "deadline": deadline.isoformat(),
        "days_elapsed": max(0, elapsed),
        "total_days": total_duration,
        "days_remaining": remaining,
        "formula": "linear: ((today - start_date) / (deadline - start_date)) * 100",
    }


def assess_task_risk(task, today=None, blocked_dependencies=False):
    task_id = task["id"]
    actual_progress = float(task.get("progress_percent", task.get("progress_pct", 0.0)))
    schedule = expected_progress_for_task(task, today)

    # Case 1: Insufficient schedule information
    if schedule.get("expected_progress") is None:
        return {
            "task_id": task_id,
            "actual_progress": actual_progress,
            "expected_progress": None,
            "progress_gap": None,
            "deadline": None,
            "is_past_deadline": False,
            "risk_level": RiskLevel.LOW.value,
            "risk_status": RiskStatus.INSUFFICIENT_INFORMATION.value,
            "supporting_evidence": [
                f"Actual progress is currently {actual_progress}%.",
                "Task start_date or deadline is not set in database."
            ],
            "warnings": ["Insufficient schedule data to compute delay risk."]
        }

    expected_progress = schedule["expected_progress"]
    days_remaining = schedule["days_remaining"]
    deadline_str = schedule["deadline"]
    gap = round(expected_progress - actual_progress, 1)

    evidence = [
        f"Actual progress: {actual_progress}%.",
        f"Expected progress: {expected_progress}% (based on {schedule['days_elapsed']} of {schedule['total_days']} days elapsed).",
        f"Progress gap: {gap} percentage points.",
        f"Deadline: {deadline_str} ({days_remaining} days remaining)."
    ]
    warnings = []

    # Case 2: Past deadline and incomplete -> ACTUAL DELAY / CRITICAL
    if days_remaining < 0 and actual_progress < 100.0:
        risk_level = RiskLevel.CRITICAL
        risk_status = RiskStatus.ACTUAL_DELAY
        warnings.append(
            f"CRITICAL: Task is overdue by {abs(days_remaining)} days and remains {round(100 - actual_progress, 1)}% incomplete."
        )

    elif actual_progress < 100.0 and (task.get("status", "").lower() == "blocked" or blocked_dependencies):
        risk_level = RiskLevel.HIGH
        risk_status = RiskStatus.POTENTIAL_DELAY
        evidence.append("Task is blocked or has unfinished prerequisites.")

    # Case 3: Progress gap > 30% -> HIGH RISK
    elif gap > 30.0:
        risk_level = RiskLevel.HIGH
        risk_status = RiskStatus.POTENTIAL_DELAY
        warnings.append(
            f"HIGH RISK: Significant progress deficit of {gap}%. Velocity insufficient to meet deadline."
        )

    # Case 4: Progress gap between 10% and 30% -> MEDIUM RISK
    elif gap > 10.0:
        risk_level = RiskLevel.MEDIUM
        risk_status = RiskStatus.POTENTIAL_DELAY
        warnings.append(
            f"MEDIUM RISK: Moderate lag of {gap}%. Monitoring recommended."
        )

    # Case 5: On track or ahead -> LOW RISK
    else:
        risk_level = RiskLevel.LOW
        risk_status = RiskStatus.ON_TRACK

    return {
        "task_id": task_id,
        "actual_progress": actual_progress,
        "expected_progress": expected_progress,
        "progress_gap": gap,
        "deadline": deadline_str,
        "is_past_deadline": days_remaining < 0,
        "risk_level": risk_level.value,
        "risk_status": risk_status.value,
        "supporting_evidence": evidence,
        "warnings": warnings,
    }
