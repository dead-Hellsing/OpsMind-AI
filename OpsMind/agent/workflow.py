"""Operations routing and the handoff point for the future diagnosis node."""
from typing import Any

from agent.problem_solving_contract import ProblemSolvingInput
from agent.schedule import assess_task_risk
from agent.schemas import TaskMonitoringReport
from agent.state import OpsMindAgentState
from database.queries import get_available_employees_with_skills, get_task_full_context
from services.approval_service import employee_fits
from database.db import get_connection
from services.capacity import capacity_profile, required_hours


def _candidates(task):
    candidates = list(get_available_employees_with_skills())
    with get_connection() as conn:
        for employee in candidates:
            employee.update(capacity_profile(conn, employee, task, exclude_task_id=task["id"]))
    return sorted(
        (e for e in candidates if e["id"] != task["assigned_to"]),
        key=lambda e: (not employee_fits(e, task), e["workload_percent"], -e["available_hours"], e["id"]),
    )


def _operations(state):
    context = get_task_full_context(state["task_id"])
    if context is None:
        raise ValueError("Task does not exist.")
    task = context["task"]
    if state["request_type"] == "plan_task":
        if task["assigned_to"] is not None or task["status"] != "Pending":
            raise ValueError("Select an unassigned pending task.")
        if not task["required_skills"]:
            return {"planning_reason": "Add required skills before generating an assignment."}
        candidates = [e for e in _candidates(task) if employee_fits(e, task)]
        if not candidates:
            return {"planning_reason": "No active employee has the required skills and free hours."}
        candidate = candidates[0]
        reason = (
            f"{candidate['name']} meets the required skill levels and has "
            f"{candidate['available_hours']:g} available hours between {candidate['capacity_start']} and "
            f"{candidate['capacity_end']} for {required_hours(task):g} hours of planned effort. "
            f"{candidate['capacity_assumption']}"
        )
        if state.get("use_llm"):
            from agent.operations_agent import OperationsAgent

            plan = OperationsAgent().plan_task(task["id"])
            candidate = next((e for e in candidates if e["id"] == plan.recommended_employee_id), None)
            if plan.recommendation_status.value != "Recommended" or candidate is None:
                return {"planning_reason": "The model did not return a valid, qualified candidate."}
            reason = plan.explanation
        return {"planning_employee_id": candidate["id"], "planning_reason": reason}
    if state["request_type"] != "monitor_task":
        raise ValueError("Unsupported Operations request.")

    report_data = assess_task_risk(
        task, blocked_dependencies=any(d["status"] != "Completed" for d in context["dependencies"])
    )
    review = (
        task["assigned_to"] is not None
        and task["status"] != "Completed"
        and report_data["risk_level"] in {"High", "Critical"}
        and report_data["risk_status"] != "Insufficient_Information"
    )
    report = TaskMonitoringReport.model_validate(report_data).model_copy(
        update={"requires_problem_solving_review": review}
    )
    return {"monitoring_report": report, "requires_problem_solving": review, "risk_detected": review}


def _prepare_problem_solving(state):
    task_id = state["task_id"]
    context = get_task_full_context(task_id)
    if context is None:
        raise ValueError("Task no longer exists.")
    payload = ProblemSolvingInput(
        task_id=task_id,
        monitoring_report=state["monitoring_report"],
        candidate_employees=_candidates(context["task"]),
        **context,
    )
    return {"problem_solving_input": payload}


def _route(state):
    return "prepare_problem_solving" if state.get("requires_problem_solving") else "finish"


def _diagnose(state):
    from agent.problem_solving_agent import analyze_problem

    return {"problem_solving_output": analyze_problem(state["problem_solving_input"])}


def _make_graph():
    from langgraph.graph import END, START, StateGraph

    graph = StateGraph(OpsMindAgentState)
    graph.add_node("operations", _operations)
    graph.add_node("prepare_problem_solving", _prepare_problem_solving)
    graph.add_edge(START, "operations")
    graph.add_conditional_edges("operations", _route, {"prepare_problem_solving": "prepare_problem_solving", "finish": END})
    graph.add_node("diagnose_problem", _diagnose)
    graph.add_conditional_edges("prepare_problem_solving", lambda s: bool(s.get("diagnose")),
                                {True: "diagnose_problem", False: END})
    graph.add_edge("diagnose_problem", END)
    return graph.compile()


def run_operations(request_type: str, task_id: int, use_llm: bool = False, *, diagnose: bool = False) -> dict[str, Any]:
    state: OpsMindAgentState = {"request_type": request_type, "task_id": task_id, "use_llm": use_llm, "diagnose": diagnose}
    try:
        graph = _make_graph()
    except ModuleNotFoundError as exc:
        if exc.name != "langgraph":
            raise
        state.update(_operations(state))
        if _route(state) == "prepare_problem_solving":
            state.update(_prepare_problem_solving(state))
            if diagnose:
                state.update(_diagnose(state))
        return state
    return graph.invoke(state)
