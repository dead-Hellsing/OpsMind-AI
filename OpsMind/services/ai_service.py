"""Translate workflow results into manager-reviewable recommendations."""
import json

from agent.problem_solving_contract import ProblemSolvingInput, ProblemSolvingOutput
from agent.workflow import run_operations
from database.db import get_connection
from services.problem_solving_store import save_diagnosis_recommendation


def request_assignment(task_id, use_llm=False):
    result = run_operations("plan_task", task_id, use_llm)
    employee_id = result.get("planning_employee_id")
    if employee_id is None:
        return result
    action = {"action": "ASSIGN", "employee_id": employee_id}
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        task = conn.execute("SELECT assigned_to, status FROM Tasks WHERE id=?", (task_id,)).fetchone()
        if not task or task["assigned_to"] is not None or task["status"] != "Pending":
            raise ValueError("The task changed. Run planning again on a pending task.")
        existing = conn.execute(
            """SELECT id, proposed_action_json FROM Agent_Recommendations
               WHERE task_id=? AND recommendation_type='ASSIGN_TASK' AND status='PENDING'""", (task_id,)
        ).fetchone()
        if existing:
            result["recommendation_id"] = existing["id"]
            if json.loads(existing["proposed_action_json"]) != action:
                result["planning_reason"] = "Review or reject the previous pending recommendation before generating a different candidate."
        else:
            cursor = conn.execute(
                """INSERT INTO Agent_Recommendations
                   (task_id, agent_name, recommendation_type, proposed_action_json, reasoning)
                   VALUES (?, 'Operations Agent', 'ASSIGN_TASK', ?, ?)""",
                (task_id, json.dumps(action), result["planning_reason"]),
            )
            result["recommendation_id"] = cursor.lastrowid
    return result


def receive_problem_solving_output(payload: ProblemSolvingInput, output: ProblemSolvingOutput) -> int | None:
    """Ready for the new Agent to call after analysis. A diagnosis alone needs no approval."""
    output = ProblemSolvingOutput.model_validate(output)
    if output.task_id != payload.task_id:
        raise ValueError("The returned task_id does not match the handoff.")
    if output.proposed_action is None:
        return None
    action = output.proposed_action.model_dump(mode="json")
    if action["action"] in {"SPLIT_TASK", "CHANGE_PRIORITY"}:
        output.proposed_action.check_scope(payload.task)
        if action["action"] == "SPLIT_TASK":
            from services.approval_service import employee_fits
            target = next((e for e in payload.candidate_employees if e["id"] == action["to_employee_id"]), None)
            part = {"estimated_hours": action["subtask_hours"], "required_skills": action["required_skills"]}
            if target is None or not employee_fits(target, part):
                raise ValueError("The proposed employee cannot take the delegated work.")
    if action["action"] == "REASSIGN":
        from services.approval_service import employee_fits

        target = next((e for e in payload.candidate_employees if e["id"] == action["to_employee_id"]), None)
        if (
            action["from_employee_id"] != payload.task["assigned_to"]
            or target is None
            or not employee_fits(target, payload.task)
        ):
            raise ValueError("The proposal must use the current assignee and a qualified candidate.")
    if action["action"] == "EXTEND_DEADLINE":
        from datetime import date

        deadline = date.fromisoformat(action["new_deadline"])
        if deadline <= date.fromisoformat(payload.task["deadline"]) or deadline <= date.today():
            raise ValueError("The proposed deadline must be later than the current deadline and today.")
    evidence_lines = [f"{cause.cause} ({cause.confidence:.0%}): {'; '.join(cause.evidence)}" for cause in output.causes]
    reasoning = "\n".join([output.reasoning, *evidence_lines])
    if output.uncertain:
        reasoning += "\nDiagnosis is uncertain."
    if output.expected_impact:
        reasoning += f"\nExpected impact: {output.expected_impact}"
    return save_diagnosis_recommendation(
        agent_name="Problem-Solving Agent", task_id=payload.task_id,
        recommendation_type=action["action"], proposed_action=action, reasoning=reasoning,
        diagnosis_summary=output.diagnosis_summary, confidence_score=output.confidence_score,
    )
