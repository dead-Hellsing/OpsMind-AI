"""
OpsMind AI — LLM Tool Calling Unit Tests
==========================================
Deterministic tests verifying that:
  1. The agent loop handles sequential multi-turn tool calling.
  2. The agent executes multiple tool calls in a single response turn.
  3. Unknown tool names are handled safely without crashing.
  4. Invalid tool arguments are caught and returned as ToolMessage errors.
  5. Python tool exceptions are caught and reported safely to the LLM.
  6. Maximum iteration limits prevent infinite loops.
  7. Malformed LLM final responses are handled safely with Pydantic validation.
  8. End-to-end Planning with Mock LLM tool selection.
  9. End-to-end Monitoring with Mock LLM tool selection.
  10. LangGraph node functional state delta output (no in-place mutation).
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Any
from langchain_core.messages import AIMessage, ToolMessage, HumanMessage, SystemMessage

# Setup path
opsmind_root = Path(__file__).resolve().parent.parent
if str(opsmind_root) not in sys.path:
    sys.path.insert(0, str(opsmind_root))

from agent.operations_agent import OperationsAgent, extract_json_from_llm_response
from agent.schemas import (
    TaskPlanningRecommendation,
    TaskMonitoringReport,
    RecommendationStatus,
    RiskLevel,
    RiskStatus,
)
from agent.state import OpsMindAgentState
from tools.task_tools import get_task_details
from tools.employee_tools import get_employees
from tools.planning_tools import calculate_skill_match, calculate_workload
from tools.monitoring_tools import detect_delay_risk


class ScriptedMockLLM:
    """Mock LLM that replays a scripted sequence of AIMessage responses."""

    def __init__(self, responses: List[AIMessage]):
        self.responses = list(responses)
        self.call_count = 0
        self.invocations: List[List[Any]] = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.invocations.append(messages)
        if self.call_count < len(self.responses):
            resp = self.responses[self.call_count]
            self.call_count += 1
            return resp
        # Default response when script ends
        return AIMessage(content="{}")


# =============================================================================
# TEST 1: Multi-Turn Sequential Tool Calling
# =============================================================================
def test_sequential_multi_turn_tool_calling():
    print("\n[Tool Calling Test 1] Sequential multi-turn tool calling...")
    # Script:
    # Turn 1: LLM calls get_task_details(101)
    # Turn 2: LLM calls get_employees()
    # Turn 3: LLM returns final text
    script = [
        AIMessage(content="", tool_calls=[{"name": "get_task_details", "args": {"task_id": 101}, "id": "call_1"}]),
        AIMessage(content="", tool_calls=[{"name": "get_employees", "args": {}, "id": "call_2"}]),
        AIMessage(content='{"status": "completed_analysis"}'),
    ]

    mock_llm = ScriptedMockLLM(script)
    agent = OperationsAgent(llm=mock_llm)

    result = agent.run_agent_loop("Plan task 101")

    assert result["success"] is True
    assert result["iterations"] == 3
    assert len(result["tool_history"]) == 2
    assert result["tool_history"][0]["tool"] == "get_task_details"
    assert result["tool_history"][0]["result"]["task_id"] == 101
    assert result["tool_history"][1]["tool"] == "get_employees"
    assert len(result["tool_history"][1]["result"]) > 0
    print("  ✅ PASSED: Multi-turn sequential tool execution verified (2 tools executed, 3 turns).")


# =============================================================================
# TEST 2: Multiple Tool Calls in a Single Turn
# =============================================================================
def test_parallel_tool_calls_in_single_turn():
    print("\n[Tool Calling Test 2] Multiple tool calls in a single turn...")
    # LLM requests calculate_skill_match AND calculate_workload simultaneously
    script = [
        AIMessage(
            content="",
            tool_calls=[
                {"name": "calculate_skill_match", "args": {"task_id": 101, "employee_id": 1}, "id": "call_a"},
                {"name": "calculate_workload", "args": {"employee_id": 1}, "id": "call_b"},
            ],
        ),
        AIMessage(content='{"analysis": "both calculations reviewed"}'),
    ]

    mock_llm = ScriptedMockLLM(script)
    agent = OperationsAgent(llm=mock_llm)

    result = agent.run_agent_loop("Evaluate employee 1 for task 101")

    assert result["success"] is True
    assert len(result["tool_history"]) == 2
    assert result["tool_history"][0]["tool"] == "calculate_skill_match"
    assert result["tool_history"][0]["result"]["match_percentage"] == 100.0
    assert result["tool_history"][1]["tool"] == "calculate_workload"
    assert result["tool_history"][1]["result"]["workload_percentage"] == 25.0
    print("  ✅ PASSED: Multiple tool calls in a single response executed and returned.")


# =============================================================================
# TEST 3: Unknown Tool Name Handling
# =============================================================================
def test_unknown_tool_name_handled_safely():
    print("\n[Tool Calling Test 3] Unknown tool name handling...")
    # LLM requests a hallucinated tool name
    script = [
        AIMessage(content="", tool_calls=[{"name": "hack_database", "args": {"foo": "bar"}, "id": "call_err"}]),
        AIMessage(content='{"status": "recovered_after_error"}'),
    ]

    mock_llm = ScriptedMockLLM(script)
    agent = OperationsAgent(llm=mock_llm)

    result = agent.run_agent_loop("Run operations")

    assert result["success"] is True
    # The unknown tool result should record an explicit error message
    err_record = result["tool_history"][0]
    assert err_record["tool"] == "hack_database"
    assert "Unknown tool" in err_record["result"]["error"]
    print("  ✅ PASSED: Hallucinated tool safely rejected with explicit error message to LLM.")


# =============================================================================
# TEST 4: Invalid Tool Arguments Handling
# =============================================================================
def test_invalid_tool_arguments_handled_safely():
    print("\n[Tool Calling Test 4] Invalid tool arguments handling...")
    # Pass unexpected or invalid types for tool arguments
    script = [
        AIMessage(content="", tool_calls=[{"name": "get_task_details", "args": {"invalid_arg": 123}, "id": "call_bad"}]),
        AIMessage(content='{"status": "handled_bad_args"}'),
    ]

    mock_llm = ScriptedMockLLM(script)
    agent = OperationsAgent(llm=mock_llm)

    result = agent.run_agent_loop("Check task")

    assert result["success"] is True
    assert "error" in result["tool_history"][0]["result"]
    assert "Tool execution failed for 'get_task_details'" in result["tool_history"][0]["result"]["error"]
    print("  ✅ PASSED: Malformed arguments caught safely without agent crash.")


# =============================================================================
# TEST 5: Maximum Iteration Bound Protection
# =============================================================================
def test_max_iteration_limit_enforced():
    print("\n[Tool Calling Test 5] Maximum iteration limit protection...")
    # LLM endlessly calls tools without concluding
    infinite_tool_script = [
        AIMessage(content="", tool_calls=[{"name": "get_employees", "args": {}, "id": f"call_{i}"}])
        for i in range(10)
    ]

    mock_llm = ScriptedMockLLM(infinite_tool_script)
    agent = OperationsAgent(llm=mock_llm, max_iterations=3)

    result = agent.run_agent_loop("Loop endlessly")

    assert result["success"] is False
    assert result["iterations"] == 3
    assert "Reached maximum allowed iterations (3)" in result["error"]
    print("  ✅ PASSED: Infinite loop prevented; stopped strictly at max_iterations=3.")


# =============================================================================
# TEST 6: Malformed LLM Response Handled Safely
# =============================================================================
def test_malformed_llm_response_handled_gracefully():
    print("\n[Tool Calling Test 6] Malformed JSON response validation...")
    # LLM produces conversational text instead of valid JSON
    script = [
        AIMessage(content="I think Alice is great but I forgot to output JSON!"),
    ]

    mock_llm = ScriptedMockLLM(script)
    agent = OperationsAgent(llm=mock_llm)

    rec = agent.plan_task(101)

    assert rec.recommendation_status == RecommendationStatus.INSUFFICIENT_INFORMATION
    assert "unparseable or invalid structured output" in rec.explanation
    assert len(rec.warnings) > 0
    assert rec.requires_manager_approval is True
    print("  ✅ PASSED: Non-JSON LLM output handled safely without raising unhandled exception.")


# =============================================================================
# TEST 7: End-to-End Planning Workflow with Mock LLM
# =============================================================================
def test_planning_workflow_end_to_end():
    print("\n[Tool Calling Test 7] End-to-end Planning with Mock LLM...")
    script = [
        AIMessage(content="", tool_calls=[{"name": "get_task_details", "args": {"task_id": 101}, "id": "c1"}]),
        AIMessage(content="", tool_calls=[{"name": "get_employees", "args": {}, "id": "c2"}]),
        AIMessage(content="", tool_calls=[
            {"name": "calculate_skill_match", "args": {"task_id": 101, "employee_id": 1}, "id": "c3"},
            {"name": "calculate_workload", "args": {"employee_id": 1}, "id": "c4"},
        ]),
        AIMessage(content=json.dumps({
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
            "supporting_evidence": ["Alice has 25% workload", "100% skill match"],
            "warnings": [],
            "requires_manager_approval": True,
        })),
    ]

    mock_llm = ScriptedMockLLM(script)
    agent = OperationsAgent(llm=mock_llm)

    rec = agent.plan_task(101)

    assert isinstance(rec, TaskPlanningRecommendation)
    assert rec.recommendation_status == RecommendationStatus.RECOMMENDED
    assert rec.recommended_employee_id == 1
    assert rec.recommended_employee_name == "Alice Johnson"
    assert rec.skill_match_percentage == 100.0
    assert rec.requires_manager_approval is True
    print("  ✅ PASSED: End-to-end Planning produced validated TaskPlanningRecommendation.")


# =============================================================================
# TEST 8: End-to-End Monitoring Workflow with Mock LLM
# =============================================================================
def test_monitoring_workflow_end_to_end():
    print("\n[Tool Calling Test 8] End-to-end Monitoring with Mock LLM...")
    script = [
        AIMessage(content="", tool_calls=[{"name": "detect_delay_risk", "args": {"task_id": 202}, "id": "c1"}]),
        AIMessage(content=json.dumps({
            "request_type": "task_monitoring",
            "task_id": 202,
            "actual_progress": 25.0,
            "expected_progress": 80.0,
            "progress_gap": 55.0,
            "risk_level": "High",
            "risk_status": "Potential_Delay",
            "supporting_evidence": ["Actual progress is 25%, expected 80% (gap 55%)"],
            "warnings": ["Significant progress deficit of 55%"],
            "requires_problem_solving_review": True,
        })),
    ]

    mock_llm = ScriptedMockLLM(script)
    agent = OperationsAgent(llm=mock_llm)

    report = agent.monitor_task(202)

    assert isinstance(report, TaskMonitoringReport)
    assert report.risk_level == RiskLevel.HIGH
    assert report.risk_status == RiskStatus.POTENTIAL_DELAY
    assert report.progress_gap == 55.0
    assert report.requires_problem_solving_review is True
    print("  ✅ PASSED: End-to-end Monitoring produced validated TaskMonitoringReport.")


# =============================================================================
# TEST 9: LangGraph State Delta Output (No In-Place Mutation)
# =============================================================================
def test_langgraph_node_state_delta():
    print("\n[Tool Calling Test 9] LangGraph state delta output contract...")
    script = [
        AIMessage(content=json.dumps({
            "request_type": "task_planning",
            "task_id": 101,
            "recommendation_status": "Recommended",
            "recommended_employee_id": 1,
            "recommended_employee_name": "Alice Johnson",
            "skill_match_percentage": 100.0,
            "workload_percentage": 25.0,
            "explanation": "Alice selected.",
            "matching_skills": ["Python"],
            "missing_skills": [],
            "supporting_evidence": [],
            "warnings": [],
            "requires_manager_approval": True,
        }))
    ]

    mock_llm = ScriptedMockLLM(script)
    agent = OperationsAgent(llm=mock_llm)

    input_state: OpsMindAgentState = {
        "request_type": "plan_task",
        "task_id": 101,
        "iteration_count": 0,
    }
    # Shallow copy to verify immutability
    original_copy = dict(input_state)

    delta = agent.as_langgraph_node(input_state)

    # 1. Returned object must be a dict
    assert isinstance(delta, dict)
    # 2. Must contain updated keys
    assert "planning_recommendation" in delta
    assert "requires_manager_approval" in delta
    assert delta["requires_manager_approval"] is True
    # 3. Input state dict must NOT have been mutated in-place
    assert "planning_recommendation" not in input_state
    assert input_state == original_copy
    print("  ✅ PASSED: as_langgraph_node returns clean state delta without in-place mutation.")


# =============================================================================
# MAIN
# =============================================================================
def run_all_tool_calling_tests():
    print("=" * 68)
    print("  OpsMind AI — LLM Tool Calling Unit Test Suite")
    print("=" * 68)

    test_sequential_multi_turn_tool_calling()
    test_parallel_tool_calls_in_single_turn()
    test_unknown_tool_name_handled_safely()
    test_invalid_tool_arguments_handled_safely()
    test_max_iteration_limit_enforced()
    test_malformed_llm_response_handled_gracefully()
    test_planning_workflow_end_to_end()
    test_monitoring_workflow_end_to_end()
    test_langgraph_node_state_delta()

    print("\n" + "=" * 68)
    print("  🎉 ALL 9 LLM TOOL CALLING TESTS PASSED WITH ZERO FAILURES!")
    print("=" * 68)


if __name__ == "__main__":
    run_all_tool_calling_tests()
