"""Dated effort reservations. Hours are spread evenly across Mon–Fri workdays.

Explicit remaining effort is used when present, otherwise the full estimate is
reserved conservatively. Progress percentage is never converted to labor hours.
Overdue work is carried into a five-workday recovery window, not silently dropped.
"""
from datetime import date, timedelta


def required_hours(task):
    remaining = task.get("remaining_hours")
    return float(task["estimated_hours"] if remaining is None else remaining)


def workdays(start, end):
    if (end - start).days > 3660:
        raise ValueError("The planning horizon cannot exceed ten years.")
    return [start + timedelta(days=i) for i in range((end-start).days+1)
            if (start + timedelta(days=i)).weekday() < 5]


def recovery_window(today):
    return workdays(today, today + timedelta(days=8))[:5]


def task_days(task, today):
    deadline = date.fromisoformat(task["deadline"])
    start = date.fromisoformat(task["start_date"]) if task.get("start_date") else today
    if deadline < start:
        raise ValueError("The task deadline precedes its start date.")
    if deadline < today:
        return recovery_window(today), True
    return workdays(max(start, today), deadline), False


def capacity_profile(conn, employee, task, *, today=None, exclude_task_id=None):
    today = today or date.today()
    employee = dict(employee)
    task = dict(task)
    days, overdue = task_days(task, today)
    assigned = [dict(r) for r in conn.execute(
        """SELECT t.*, f.remaining_hours FROM Tasks t LEFT JOIN Task_Effort f ON f.task_id=t.id
           WHERE t.assigned_to=? AND t.status!='Completed'""", (employee["id"],))]
    tracked = sum(t["estimated_hours"] for t in assigned)
    # The legacy total may include commitments outside OpsMind. Preserve those.
    background = max(0, employee["current_workload_hours"] - tracked)
    daily_limit = employee["max_capacity_hours"] / 5
    booked = {day: background / 5 for day in days}
    for existing in assigned:
        if existing["id"] == exclude_task_id:
            continue
        existing_days, _ = task_days(existing, today)
        if not existing_days:
            # An overdue weekend-only plan must still consume future capacity.
            existing_days = recovery_window(today)
        daily_hours = required_hours(existing) / len(existing_days)
        for day in set(existing_days) & booked.keys():
            booked[day] += daily_hours
    free = [max(0, daily_limit-booked[day]) for day in days]
    available = min(free) * len(days) if free else 0
    allocated = sum(booked.values())
    capacity = daily_limit * len(days)
    return {
        "available_hours": round(available, 6),
        "workload_percent": round(allocated/capacity*100, 1) if capacity else 0,
        "scheduled_workload_hours": round(allocated, 2),
        "scheduled_capacity_hours": round(capacity, 2),
        "capacity_start": days[0].isoformat() if days else None,
        "capacity_end": days[-1].isoformat() if days else None,
        "capacity_workdays": len(days),
        "background_weekly_hours": round(background, 2),
        "capacity_assumption": "Recovery window: next five workdays; deadline remains overdue." if overdue
            else "Effort spread evenly over Mon-Fri workdays; busiest day limits availability.",
        "daily_capacity": [{"date": day.isoformat(), "booked_hours": round(booked[day], 3),
                            "capacity_hours": round(daily_limit, 3)} for day in days],
    }


def with_effort(conn, task):
    task = dict(task)
    effort = conn.execute("SELECT remaining_hours FROM Task_Effort WHERE task_id=?", (task["id"],)).fetchone()
    task["remaining_hours"] = effort[0] if effort else None
    return task
