"""Observe delivery after an approved action without attributing causality."""
import json
from agent.schedule import assess_task_risk
from database.db import get_connection


def snapshot(conn, task_id):
    task = dict(conn.execute("SELECT * FROM Tasks WHERE id=?", (task_id,)).fetchone())
    history = conn.execute("SELECT coalesce(max(id),0) FROM Progress_History WHERE task_id=?", (task_id,)).fetchone()[0]
    return {"task_id": task_id, "progress": task["progress_percent"], "history_id": history,
            "gap": assess_task_risk(task)["progress_gap"], "deadline": task["deadline"]}


def start_followup(conn, recommendation_id, task_id, details):
    task_ids = [task_id]
    if details.get("child_task_id"):
        task_ids.append(details["child_task_id"])
    baseline = [snapshot(conn, task) for task in task_ids]
    conn.execute("INSERT INTO Action_Followups(recommendation_id,task_id,baseline_json) VALUES(?,?,?)",
                 (recommendation_id, task_id, json.dumps(baseline)))


def list_followups():
    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute("""SELECT f.*,t.title AS task_title,r.recommendation_type
            FROM Action_Followups f JOIN Tasks t ON t.id=f.task_id
            JOIN Agent_Recommendations r ON r.id=f.recommendation_id ORDER BY f.id DESC""")]
        newest = {}
        for row in rows:
            if row["task_id"] in newest:
                row.update(outcome="SUPERSEDED", explanation="A later action is being followed for this task.", observations=[])
                row.pop("baseline_json")
                continue
            newest[row["task_id"]] = row["id"]
            baseline = json.loads(row.pop("baseline_json"))
            observations = []
            for before in baseline:
                task_row = conn.execute("SELECT * FROM Tasks WHERE id=?", (before["task_id"],)).fetchone()
                if task_row is None:
                    observations.append({"missing": True, "has_update": False, "completed": False})
                    continue
                task = dict(task_row)
                current = snapshot(conn, task["id"])
                recent = list(conn.execute("SELECT id,progress_percent FROM Progress_History WHERE task_id=? ORDER BY id DESC LIMIT 2",
                                           (task["id"],)))
                previous_progress = recent[1]["progress_percent"] if len(recent) > 1 and recent[1]["id"] > before["history_id"] else before["progress"]
                blocked = conn.execute("""SELECT 1 FROM Task_Dependencies d JOIN Tasks p
                    ON p.id=d.depends_on_task_id WHERE d.task_id=? AND p.status!='Completed' LIMIT 1""", (task["id"],)).fetchone()
                observations.append({"task_id": task["id"], "title": task["title"],
                    "progress_before": before["progress"], "progress_now": current["progress"],
                    "has_update": current["history_id"] > before["history_id"],
                    "latest_history_id": current["history_id"],
                    "latest_progress_change": current["progress"] - previous_progress,
                    "completed": task["status"] == "Completed", "blocked": bool(blocked) or task["status"] == "Blocked",
                    "risk": assess_task_risk(task, blocked_dependencies=bool(blocked))["risk_level"]})
            if any(o.get("missing") for o in observations):
                outcome, explanation = "NEEDS_REVIEW", "Some task evidence is missing. Review the action manually."
            elif all(o["completed"] for o in observations):
                outcome, explanation = "COMPLETED", "All work covered by this action has been completed."
            elif not any(o["has_update"] for o in observations):
                outcome, explanation = "AWAITING_UPDATE", "Waiting for a progress update after execution. Changing a deadline alone is not delivery."
            elif any(o["blocked"] for o in observations if not o["completed"]):
                outcome, explanation = "NEEDS_REVIEW", "Work is still blocked after a new progress update. Reassess the cause."
            elif any(o["risk"] in {"High", "Critical"} for o in observations if not o["completed"]):
                outcome, explanation = "NEEDS_REVIEW", "A new update is available, but the work is still at high schedule risk. Reassess the cause."
            elif any(o["has_update"] and o["latest_progress_change"] > 0
                     and o["latest_history_id"] == max(item["latest_history_id"] for item in observations)
                     for o in observations):
                outcome, explanation = "PROGRESS_OBSERVED", "New delivery progress was reported. Continue monitoring; this alone does not prove the action caused improvement."
            else:
                outcome, explanation = "NEEDS_REVIEW", "A new update shows no delivery progress. Investigate before choosing another action."
            row.update(outcome=outcome, explanation=explanation, observations=observations)
        return rows
