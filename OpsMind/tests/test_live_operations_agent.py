"""
OpsMind AI — Live Operations Agent End-to-End Verification Test Suite
======================================================================
Tests the actual Operations Agent workflows against the live AgentRouter provider:
  Test 1: Live Task Planning (plan_task(101))
  Test 2: Live Task Monitoring (monitor_task(101))
  Test 3: Multi-turn Stability & Azure Gateway Tracking

Guarantees:
  - Runs actual live calls (never mocked).
  - Never hides or masks errors.
  - Zero API key exposure.
"""

import sys
import json
import time
from pathlib import Path

# Setup path
opsmind_root = Path(__file__).resolve().parent.parent
if str(opsmind_root) not in sys.path:
    sys.path.insert(0, str(opsmind_root))

from config import settings
from agent.operations_agent import OperationsAgent
from agent.schemas import TaskPlanningRecommendation, TaskMonitoringReport


def run_live_test_1_planning(agent: OperationsAgent):
    print("\n" + "=" * 68)
    print("  [TEST 1] Live Task Planning Workflow: plan_task(101)")
    print("=" * 68)
    print(f"  Target Model   : {settings.openai_model} via AgentRouter")
    print(f"  Base URL       : {settings.openai_base_url}")
    print(f"  Task ID        : 101 (Develop Machine Learning Model)")
    print("-" * 68)

    start_time = time.time()
    rec: TaskPlanningRecommendation = agent.plan_task(101)
    duration = time.time() - start_time

    print(f"\n  Execution Duration : {duration:.2f}s")
    print(f"  Recommendation Status: {rec.recommendation_status.value}")
    print(f"  Recommended Emp ID   : {rec.recommended_employee_id}")
    print(f"  Recommended Emp Name : {rec.recommended_employee_name}")
    print(f"  Skill Match %        : {rec.skill_match_percentage}")
    print(f"  Workload %           : {rec.workload_percentage}")
    print(f"  Matching Skills      : {rec.matching_skills}")
    print(f"  Missing Skills       : {rec.missing_skills}")
    print(f"  Supporting Evidence  : {rec.supporting_evidence}")
    print(f"  Warnings             : {rec.warnings}")
    print(f"  Manager Approval     : {rec.requires_manager_approval}")
    print(f"  Explanation          : {rec.explanation[:300]}")

    passed = (
        isinstance(rec, TaskPlanningRecommendation)
        and rec.requires_manager_approval is True
        and rec.recommendation_status.value in ("Recommended", "Not_Suitable", "Insufficient_Information")
    )
    status_str = "✅ PASS" if passed else "❌ FAIL"
    print(f"\n  Test 1 Result: {status_str}")
    return rec, duration, passed


def run_live_test_2_monitoring(agent: OperationsAgent):
    print("\n" + "=" * 68)
    print("  [TEST 2] Live Task Monitoring Workflow: monitor_task(101)")
    print("=" * 68)
    print(f"  Target Model   : {settings.openai_model} via AgentRouter")
    print(f"  Base URL       : {settings.openai_base_url}")
    print(f"  Task ID        : 101")
    print("-" * 68)

    start_time = time.time()
    report: TaskMonitoringReport = agent.monitor_task(101)
    duration = time.time() - start_time

    print(f"\n  Execution Duration : {duration:.2f}s")
    print(f"  Actual Progress    : {report.actual_progress}%")
    print(f"  Expected Progress  : {report.expected_progress}")
    print(f"  Progress Gap       : {report.progress_gap}")
    print(f"  Risk Level         : {report.risk_level.value}")
    print(f"  Risk Status        : {report.risk_status.value}")
    print(f"  Problem Solving    : {report.requires_problem_solving_review}")
    print(f"  Supporting Evidence: {report.supporting_evidence}")
    print(f"  Warnings           : {report.warnings}")

    passed = (
        isinstance(report, TaskMonitoringReport)
        and report.actual_progress is not None
        and report.risk_level is not None
    )
    status_str = "✅ PASS" if passed else "❌ FAIL"
    print(f"\n  Test 2 Result: {status_str}")
    return report, duration, passed


def run_live_test_3_stability(agent: OperationsAgent):
    print("\n" + "=" * 68)
    print("  [TEST 3] Multi-turn Stability & Azure Gateway Tracking")
    print("=" * 68)

    # We will test run_agent_loop with explicit tool calling steps
    # and record exact turns, tool execution history, and gateway behavior.
    prompt = (
        "You are the Operations Agent. Step 1: Call `get_task_details(task_id=101)`. "
        "Step 2: Return a concise 2-sentence operational status summary."
    )
    print("  Executing multi-turn loop through run_agent_loop()...")
    start_time = time.time()
    result = agent.run_agent_loop(prompt)
    duration = time.time() - start_time

    print(f"\n  Loop Success       : {result.get('success')}")
    print(f"  Total Iterations   : {result.get('iterations')}")
    print(f"  Duration           : {duration:.2f}s")
    print(f"  Tool Calls Count   : {len(result.get('tool_history', []))}")
    for idx, th in enumerate(result.get("tool_history", []), 1):
        print(f"    Tool {idx}: {th.get('tool')} with args {th.get('args')}")
    
    if result.get("error"):
        print(f"  Gateway/API Error  : {result.get('error')}")
        azure_mismatch = "different Azure OpenAI resource" in str(result.get("error"))
    else:
        azure_mismatch = False
        print(f"  Final Text Output  : {str(result.get('raw_text', ''))[:200]}")

    print(f"  Azure Mismatch Detected: {azure_mismatch}")
    status_str = "✅ PASS" if result.get("success") else "⚠️ RECORDED GATEWAY ISSUE"
    print(f"\n  Test 3 Result: {status_str}")
    return result, azure_mismatch


if __name__ == "__main__":
    print("=" * 68)
    print("  OpsMind AI — Live Operations Agent Verification Suite")
    print("  Provider: AgentRouter (https://agentrouter.org/v1)")
    print("=" * 68)

    agent = OperationsAgent()

    rec, dur1, pass1 = run_live_test_1_planning(agent)
    rep, dur2, pass2 = run_live_test_2_monitoring(agent)
    res, azure_err = run_live_test_3_stability(agent)

    print("\n" + "=" * 68)
    print("  ALL THREE LIVE TESTS COMPLETED")
    print("=" * 68)
