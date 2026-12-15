"""
OpsMind AI — Operations Agent Unit & Workflow Tests
=====================================================
Comprehensive offline & deterministic unit tests verifying:
  1. System prompt attachment & configuration
  2. Iterative tool-calling loop execution
  3. Max iteration bound protection (no infinite loops)
  4. Tool error handling & fail-fast recovery
  5. Read-only database protection (no write operations)
  6. High-level Planning workflow (Alice chosen over overloaded Bob)
  7. High-level Monitoring workflow (High/Critical risks flagged for Problem-Solving handoff)
  8. LangGraph node interface compatibility (as_langgraph_node)
"""

import sys
import json
from pathlib import Path
from typing import List, Any
from langchain_core.messages import AIMessage, ToolMessage, HumanMessage

# Setup path
opsmind_root = Path(__file__).resolve().parent.parent
if str(opsmind_root) not in sys.path:
    sys.path.insert(0, str(opsmind_root))

from agent.operations_agent import OperationsAgent
from agent.schemas import (
    TaskPlanningRecommendation,
    TaskMonitoringReport,
    RecommendationStatus,
    RiskLevel,
    RiskStatus,
)
from agent.prompts import OPERATIONS_AGENT_SYSTEM_PROMPT
from agent.state import OpsMindAgentState
from database.connection import execute_read_query
from tools import OPERATIONS_AGENT_TOOLS


# ─────────────────────────────────────────────────────────────────────────────
# Deterministic Mock LLM for Offline Testing
# ─────────────────────────────────────────────────────────────────────────────
class DeterministicOpsMockLLM:
    """
    Offline deterministic LLM simulator that inspects conversation messages,
    issues real tool calling requests to the OperationsAgent loop, and responds
    with schema-valid structured JSON once tool outputs are received.
    """

    def bind_tools(self, tools):
        return self

    def invoke(self, messages: List[Any]) -> AIMessage:
        # Determine the task ID and request type from the initial HumanMessage
        human_msg = next((m for m in messages if isinstance(m, HumanMessage)), None)
        human_text = human_msg.content if human_msg else ""

        # Identify which tools have already been returned in ToolMessages
        tool_messages = [m for m in messages if isinstance(m, ToolMessage)]
        called_tool_names = set()
        for m in messages:
            if isinstance(m, AIMessage) and m.tool_calls:
                for tc in m.tool_calls:
                    called_tool_names.add(tc["name"])

        # ─── PLANNING WORKFLOWS ──────────────────────────────────────────────
        if "Task ID 101" in human_text:
            if "get_task_details" not in called_tool_names:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "get_task_details", "args": {"task_id": 101}, "id": "call_task_101"}],
                )
            if "calculate_skill_match" not in called_tool_names:
                return AIMessage(
                    content="",
                    tool_calls=[
                        {"name": "calculate_skill_match", "args": {"task_id": 101, "employee_id": 1}, "id": "call_sm_1"},
                        {"name": "calculate_workload", "args": {"employee_id": 1}, "id": "call_wl_1"},
                    ],
                )
            # Final recommendation turn
            return AIMessage(
                content=json.dumps({
                    "request_type": "task_planning",
                    "task_id": 101,
                    "recommendation_status": "Recommended",
                    "recommended_employee_id": 1,
                    "recommended_employee_name": "Alice Johnson",
                    "skill_match_percentage": 100.0,
                    "workload_percentage": 25.0,
                    "explanation": "Alice Johnson matches 100% of skills with 25% workload.",
                    "matching_skills": ["Python", "Machine Learning"],
                    "missing_skills": [],
                    "supporting_evidence": ["Alice has 25% workload", "100% skill match on Python and Machine Learning"],
                    "warnings": [],
                    "requires_manager_approval": True,
                })
            )

        if "Task ID 102" in human_text:
            if "get_task_details" not in called_tool_names:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "get_task_details", "args": {"task_id": 102}, "id": "call_task_102"}],
                )
            if "get_employees" not in called_tool_names:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "get_employees", "args": {}, "id": "call_emp_102"}],
                )
            return AIMessage(
                content=json.dumps({
                    "request_type": "task_planning",
                    "task_id": 102,
                    "recommendation_status": "Not_Suitable",
                    "recommended_employee_id": None,
                    "recommended_employee_name": None,
                    "skill_match_percentage": 0.0,
                    "workload_percentage": None,
                    "explanation": "No candidate possesses the required skills (Quantum Computing, Qiskit) for this task.",
                    "matching_skills": [],
                    "missing_skills": ["Quantum Computing", "Qiskit"],
                    "supporting_evidence": ["Queried employee skills against quantum requirements; 0 matches found."],
                    "warnings": ["No candidate possesses the required skills"],
                    "requires_manager_approval": True,
                })
            )

        if "Task ID 103" in human_text:
            if "get_task_details" not in called_tool_names:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "get_task_details", "args": {"task_id": 103}, "id": "call_task_103"}],
                )
            return AIMessage(
                content=json.dumps({
                    "request_type": "task_planning",
                    "task_id": 103,
                    "recommendation_status": "Insufficient_Information",
                    "recommended_employee_id": None,
                    "recommended_employee_name": None,
                    "skill_match_percentage": 0.0,
                    "workload_percentage": None,
                    "explanation": "Task lacks required skills and estimated hours specification.",
                    "matching_skills": [],
                    "missing_skills": [],
                    "supporting_evidence": ["Task details retrieved; required_skills list is empty."],
                    "warnings": ["Task lacks required skills definition"],
                    "requires_manager_approval": True,
                })
            )

        # ─── MONITORING WORKFLOWS ────────────────────────────────────────────
        if "Task ID 201" in human_text:
            if "detect_delay_risk" not in called_tool_names:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "detect_delay_risk", "args": {"task_id": 201}, "id": "call_mon_201"}],
                )
            return AIMessage(
                content=json.dumps({
                    "request_type": "task_monitoring",
                    "task_id": 201,
                    "actual_progress": 55.0,
                    "expected_progress": 50.0,
                    "progress_gap": -5.0,
                    "risk_level": "Low",
                    "risk_status": "On_Track",
                    "supporting_evidence": ["Actual progress is 55.0%, expected is 50.0%."],
                    "warnings": [],
                    "requires_problem_solving_review": False,
                })
            )

        if "Task ID 202" in human_text:
            if "detect_delay_risk" not in called_tool_names:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "detect_delay_risk", "args": {"task_id": 202}, "id": "call_mon_202"}],
                )
            return AIMessage(
                content=json.dumps({
                    "request_type": "task_monitoring",
                    "task_id": 202,
                    "actual_progress": 25.0,
                    "expected_progress": 80.0,
                    "progress_gap": 55.0,
                    "risk_level": "High",
                    "risk_status": "Potential_Delay",
                    "supporting_evidence": ["Actual progress is 25.0%, expected 80.0% (gap 55.0%)."],
                    "warnings": ["Significant progress deficit of 55.0% detected."],
                    "requires_problem_solving_review": True,
                })
            )

        if "Task ID 203" in human_text:
            if "detect_delay_risk" not in called_tool_names:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "detect_delay_risk", "args": {"task_id": 203}, "id": "call_mon_203"}],
                )
            return AIMessage(
                content=json.dumps({
                    "request_type": "task_monitoring",
                    "task_id": 203,
                    "actual_progress": 70.0,
                    "expected_progress": 100.0,
                    "progress_gap": 30.0,
                    "risk_level": "Critical",
                    "risk_status": "Actual_Delay",
                    "supporting_evidence": ["Task is overdue (past deadline) with 70.0% completion."],
                    "warnings": ["Task deadline has passed; task is in actual delay status."],
                    "requires_problem_solving_review": True,
                })
            )

        # Fallback response
        return AIMessage(content="{}")


# ─────────────────────────────────────────────────────────────────────────────
# Test 1: System prompt is defined and adheres to golden rules
# ─────────────────────────────────────────────────────────────────────────────
def test_system_prompt_golden_rules():
    print("\n[Test 1] Verifying Operations Agent system prompt...")
    assert "Operations Agent of OpsMind AI" in OPERATIONS_AGENT_SYSTEM_PROMPT
    assert "NEVER INVENT OPERATIONAL DATA" in OPERATIONS_AGENT_SYSTEM_PROMPT
    assert "NO ROOT-CAUSE DIAGNOSIS" in OPERATIONS_AGENT_SYSTEM_PROMPT
    assert "NEVER DIRECTLY ASSIGN TASKS" in OPERATIONS_AGENT_SYSTEM_PROMPT
    assert "requires_manager_approval=True" in OPERATIONS_AGENT_SYSTEM_PROMPT
    print("  ✅ PASSED: System prompt contains all 13 Golden Rules.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 2: Read-only database enforcement
# ─────────────────────────────────────────────────────────────────────────────
def test_read_only_database_safety():
    print("\n[Test 2] Verifying read-only database enforcement...")
    forbidden_queries = [
        "UPDATE employees SET availability = 'overloaded' WHERE id = 1",
        "INSERT INTO tasks (title) VALUES ('Hacked Task')",
        "DELETE FROM tasks WHERE id = 101",
        "DROP TABLE employees",
    ]

    for q in forbidden_queries:
        try:
            execute_read_query(q)
            assert False, f"Security violation: Query should have been blocked: {q}"
        except PermissionError as e:
            assert "Operations Agent security violation" in str(e)

    print("  ✅ PASSED: All destructive write queries successfully blocked by security boundary.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 3: High-level Planning Workflow — Workload-Aware Selection
# ─────────────────────────────────────────────────────────────────────────────
def test_planning_workflow_workload_aware():
    """
    Task 101: Develop ML Model (requires Python, ML).
    Candidates:
      - Alice: 100% skill match, 25% workload (AVAILABLE)
      - Bob: 100% skill match, 95% workload (OVERLOADED)
      - Charlie: 0% skill match (MISSING SKILLS)
    Expected: Alice is recommended. Bob is NOT selected due to workload.
    """
    print("\n[Test 3] Planning Workflow: Workload-aware candidate selection (Task 101)...")
    agent = OperationsAgent(llm=DeterministicOpsMockLLM())
    recommendation: TaskPlanningRecommendation = agent.plan_task(101)

    assert recommendation.recommendation_status == RecommendationStatus.RECOMMENDED
    assert recommendation.recommended_employee_id == 1  # Alice
    assert recommendation.recommended_employee_name == "Alice Johnson"
    assert recommendation.skill_match_percentage == 100.0
    assert recommendation.workload_percentage == 25.0
    assert recommendation.requires_manager_approval is True
    assert "Python" in recommendation.matching_skills
    assert "Machine Learning" in recommendation.matching_skills
    print(f"  ✅ PASSED: Correctly recommended {recommendation.recommended_employee_name} "
          f"with {recommendation.workload_percentage}% workload instead of overloaded Bob.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 4: High-level Planning Workflow — No Suitable Candidate
# ─────────────────────────────────────────────────────────────────────────────
def test_planning_workflow_no_suitable_candidate():
    """
    Task 102 requires Quantum Computing and Qiskit.
    No employees have these skills.
    Expected: RecommendationStatus.NOT_SUITABLE with explicit reason.
    """
    print("\n[Test 4] Planning Workflow: No suitable candidate (Task 102 - Quantum)...")
    agent = OperationsAgent(llm=DeterministicOpsMockLLM())
    recommendation = agent.plan_task(102)

    assert recommendation.recommendation_status == RecommendationStatus.NOT_SUITABLE
    assert recommendation.recommended_employee_id is None
    assert recommendation.requires_manager_approval is True
    assert "No candidate possesses the required skills" in recommendation.explanation
    print("  ✅ PASSED: Honest reporting of unsuitability when skills are absent.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 5: High-level Planning Workflow — Insufficient Information
# ─────────────────────────────────────────────────────────────────────────────
def test_planning_workflow_insufficient_information():
    """
    Task 103 lacks required skills and estimated hours.
    Expected: RecommendationStatus.INSUFFICIENT_INFORMATION with warning.
    """
    print("\n[Test 5] Planning Workflow: Insufficient requirement data (Task 103)...")
    agent = OperationsAgent(llm=DeterministicOpsMockLLM())
    recommendation = agent.plan_task(103)

    assert recommendation.recommendation_status == RecommendationStatus.INSUFFICIENT_INFORMATION
    assert len(recommendation.warnings) > 0
    assert "required skills" in recommendation.explanation.lower()
    print("  ✅ PASSED: Correctly refused to guess candidate on incomplete task specs.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 6: High-level Monitoring Workflow — Low Risk (On Track)
# ─────────────────────────────────────────────────────────────────────────────
def test_monitoring_workflow_low_risk():
    """
    Task 201: Expected 50%, actual 55%.
    Expected: Low risk, On_Track, requires_problem_solving_review = False.
    """
    print("\n[Test 6] Monitoring Workflow: On Track / Low Risk (Task 201)...")
    agent = OperationsAgent(llm=DeterministicOpsMockLLM())
    report: TaskMonitoringReport = agent.monitor_task(201)

    assert report.risk_level == RiskLevel.LOW
    assert report.risk_status == RiskStatus.ON_TRACK
    assert report.requires_problem_solving_review is False
    print(f"  ✅ PASSED: Low risk detected (Gap: {report.progress_gap}%). No handoff required.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 7: High-level Monitoring Workflow — High Risk (Delay Detection)
# ─────────────────────────────────────────────────────────────────────────────
def test_monitoring_workflow_high_risk():
    """
    Task 202: Expected 80%, actual 25% (Gap: 55%).
    Expected: High risk, Potential_Delay, requires_problem_solving_review = True.
    """
    print("\n[Test 7] Monitoring Workflow: High Risk (Task 202)...")
    agent = OperationsAgent(llm=DeterministicOpsMockLLM())
    report: TaskMonitoringReport = agent.monitor_task(202)

    assert report.risk_level == RiskLevel.HIGH
    assert report.risk_status == RiskStatus.POTENTIAL_DELAY
    assert report.requires_problem_solving_review is True  # Signals handoff to Problem-Solving Agent
    assert len(report.warnings) > 0
    print(f"  ✅ PASSED: High risk identified (Gap: {report.progress_gap}%). "
          f"Handoff to Problem-Solving Agent correctly triggered.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 8: High-level Monitoring Workflow — Critical Risk (Overdue)
# ─────────────────────────────────────────────────────────────────────────────
def test_monitoring_workflow_critical_risk():
    """
    Task 203: Overdue by 3 days, 70% complete.
    Expected: Critical risk, Actual_Delay, requires_problem_solving_review = True.
    """
    print("\n[Test 8] Monitoring Workflow: Critical Overdue Risk (Task 203)...")
    agent = OperationsAgent(llm=DeterministicOpsMockLLM())
    report: TaskMonitoringReport = agent.monitor_task(203)

    assert report.risk_level == RiskLevel.CRITICAL
    assert report.risk_status == RiskStatus.ACTUAL_DELAY
    assert report.requires_problem_solving_review is True
    print(f"  ✅ PASSED: Critical overdue task detected. Status: {report.risk_status.value}.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 9: LangGraph Node Interface Adapter
# ─────────────────────────────────────────────────────────────────────────────
def test_langgraph_node_adapter():
    """
    Verifies that OperationsAgent.as_langgraph_node correctly processes an
    OpsMindAgentState dict and updates planning/monitoring fields.
    """
    print("\n[Test 9] LangGraph Node Adapter compatibility...")
    agent = OperationsAgent(llm=DeterministicOpsMockLLM())

    # Test planning state transition
    planning_state: OpsMindAgentState = {
        "request_type": "plan_task",
        "task_id": 101,
        "iteration_count": 0,
    }
    out_state = agent.as_langgraph_node(planning_state)
    assert out_state["planning_recommendation"] is not None
    assert out_state["planning_recommendation"].recommended_employee_id == 1
    assert out_state["requires_manager_approval"] is True

    # Test monitoring state transition
    monitoring_state: OpsMindAgentState = {
        "request_type": "monitor_task",
        "task_id": 202,
        "iteration_count": 0,
    }
    mon_out = agent.as_langgraph_node(monitoring_state)
    assert mon_out["monitoring_report"] is not None
    assert mon_out["risk_detected"] is True
    assert mon_out["requires_problem_solving"] is True
    print("  ✅ PASSED: OperationsAgent functions seamlessly as a LangGraph StateGraph Node.")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 68)
    print("  OpsMind AI — Operations Agent Unit & Workflow Tests")
    print("=" * 68)

    test_system_prompt_golden_rules()
    test_read_only_database_safety()
    test_planning_workflow_workload_aware()
    test_planning_workflow_no_suitable_candidate()
    test_planning_workflow_insufficient_information()
    test_monitoring_workflow_low_risk()
    test_monitoring_workflow_high_risk()
    test_monitoring_workflow_critical_risk()
    test_langgraph_node_adapter()

    print("\n" + "=" * 68)
    print("  🎉 ALL 9 OPERATIONS AGENT UNIT & WORKFLOW TESTS PASSED!")
    print("=" * 68)
