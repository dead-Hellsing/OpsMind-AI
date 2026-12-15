"""
OpsMind AI — Agent State & LangGraph Workflow Contracts
=========================================================
Defines the state schema for future LangGraph workflow integration.
Keeping this isolated ensures the Operations Agent can be used both:
  1. Standalone in Phase 1 (Python backend / direct calls)
  2. As a StateGraph Node in Phase 2 (LangGraph orchestration)
"""

from typing import TypedDict, Optional, List, Dict, Any
from agent.problem_solving_contract import ProblemSolvingInput, ProblemSolvingOutput
from agent.schemas import TaskPlanningRecommendation, TaskMonitoringReport


class OpsMindAgentState(TypedDict, total=False):
    """
    Shared workflow state for OpsMind multi-agent orchestration.
    """
    diagnose: bool
    problem_solving_output: ProblemSolvingOutput
    use_llm: bool
    planning_employee_id: int
    planning_reason: str
    problem_solving_input: ProblemSolvingInput

    # Manager input
    request_type: str                 # "plan_task" | "monitor_task" | "general_query"
    task_id: Optional[int]
    employee_id: Optional[int]
    manager_instructions: Optional[str]

    # Operations Agent outputs
    planning_recommendation: Optional[TaskPlanningRecommendation]
    monitoring_report: Optional[TaskMonitoringReport]
    tool_history: List[Dict[str, Any]]
    risk_detected: bool

    # Problem-Solving Agent outputs (future integration)
    root_cause_analysis: Optional[str]
    problem_solving_actions: Optional[List[str]]
    requires_problem_solving: bool

    # Human-in-the-loop control
    requires_manager_approval: bool
    manager_approved: Optional[bool]
    manager_feedback: Optional[str]
    iteration_count: int
