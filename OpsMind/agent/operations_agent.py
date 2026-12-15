"""
OpsMind AI — Operations Agent Implementation
==============================================
Autonomous operations management agent for task planning and monitoring.

Architecture:
  - Genuine LLM-Driven Tool Calling Loop (LLM -> Tool Decision -> Python Tool -> LLM Analysis)
  - Configurable max iterations (stops infinite loops)
  - Pydantic v2 structured output validation (TaskPlanningRecommendation, TaskMonitoringReport)
  - Strict read-only human-in-the-loop compliance (requires_manager_approval=True)
  - Dependency Injection support (accepts custom/mock LLM for deterministic offline testing)
  - LangGraph state node ready (as_langgraph_node returns state delta)
"""

import json
import re
from typing import Dict, Any, List, Optional, Union
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.tools import BaseTool

from config import settings
from llm_client import get_llm
from agent.prompts import OPERATIONS_AGENT_SYSTEM_PROMPT
from agent.schemas import (
    TaskPlanningRecommendation,
    TaskMonitoringReport,
    RecommendationStatus,
    RiskLevel,
    RiskStatus,
)
from agent.state import OpsMindAgentState
from tools.task_tools import get_task_details
from tools.employee_tools import get_employees, get_employee_skills, get_employee_tasks
from tools.planning_tools import calculate_skill_match, calculate_workload, check_availability
from tools.monitoring_tools import calculate_expected_progress, detect_delay_risk

OPERATIONS_AGENT_TOOLS = [
    get_task_details,
    get_employees,
    get_employee_skills,
    get_employee_tasks,
    calculate_skill_match,
    calculate_workload,
    check_availability,
    calculate_expected_progress,
    detect_delay_risk,
]
TOOL_REGISTRY = {t.name: t for t in OPERATIONS_AGENT_TOOLS}


def extract_json_from_llm_response(text: Union[str, List[Any]]) -> dict:
    """
    Extracts and parses a JSON object from raw LLM text or content blocks.
    Handles Markdown code fences (```json ... ```) or embedded JSON objects.
    """
    if isinstance(text, list):
        parts = []
        for item in text:
            if isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
            elif isinstance(item, str):
                parts.append(item)
        clean = "\n".join(parts).strip()
    elif isinstance(text, str):
        clean = text.strip()
    else:
        clean = str(text).strip()

    if not clean:
        raise ValueError("LLM returned an empty response; expected JSON.")

    # Case 1: Markdown code block (```json ... ``` or ``` ... ```)
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", clean, re.DOTALL)
    if match:
        return json.loads(match.group(1))

    # Case 2: Outermost curly braces
    start = clean.find("{")
    end = clean.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(clean[start : end + 1])

    # Case 3: Direct parse attempt
    return json.loads(clean)


class OperationsAgent:
    """
    Intelligent Operations Agent for OpsMind AI.
    Handles planning (candidate recommendation) and monitoring (delay risk detection)
    driven genuinely by Gemini LLM tool calling.
    """

    def __init__(
        self,
        llm=None,
        tools: Optional[List[BaseTool]] = None,
        max_iterations: Optional[int] = None,
    ):
        """
        Initialize Operations Agent.

        Args:
            llm: Optional LangChain-compatible LLM instance. If None, uses configured Gemini LLM.
            tools: List of tools available to agent (defaults to OPERATIONS_AGENT_TOOLS).
            max_iterations: Max tool-calling loops (defaults to settings.agent_max_iterations).
        """
        self.tools = tools if tools is not None else OPERATIONS_AGENT_TOOLS
        self.tool_registry = {t.name: t for t in self.tools}
        self.max_iterations = max_iterations or settings.agent_max_iterations
        self._custom_llm = llm

    def _get_active_llm(self):
        """Returns the LLM instance bound with registered tools."""
        if self._custom_llm is not None:
            return (
                self._custom_llm.bind_tools(self.tools)
                if hasattr(self._custom_llm, "bind_tools")
                else self._custom_llm
            )
        return get_llm(tools=self.tools)

    # =========================================================================
    #  1. CORE ITERATIVE TOOL CALLING LOOP
    # =========================================================================

    def run_agent_loop(
        self,
        user_message: str,
        system_prompt: Optional[str] = None,
        max_iterations: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Executes the iterative tool calling loop:
          1. Send prompt + conversation history to LLM.
          2. If LLM requests tool call(s), validate and execute in Python.
          3. Send tool results back to LLM as ToolMessage.
          4. Repeat until LLM provides final response without tool calls or reaches limit.

        Returns:
          Dict containing:
            "success": bool
            "raw_text": Final content from LLM
            "tool_history": List of tool calls executed with args and results
            "iterations": Number of loops run
            "messages": Full conversation message history
            "error": Optional error string if loop failed
        """
        limit = max_iterations or self.max_iterations
        sys_prompt = system_prompt or OPERATIONS_AGENT_SYSTEM_PROMPT

        try:
            llm_with_tools = self._get_active_llm()
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to initialize LLM: {type(e).__name__}: {str(e)}",
                "iterations": 0,
                "tool_history": [],
            }

        messages = [
            SystemMessage(content=sys_prompt),
            HumanMessage(content=user_message),
        ]
        tool_history = []

        for iteration in range(1, limit + 1):
            try:
                response = llm_with_tools.invoke(messages)
            except Exception as e:
                return {
                    "success": False,
                    "error": f"LLM Invocation Error at iteration {iteration}: {type(e).__name__}: {str(e)}",
                    "iterations": iteration,
                    "tool_history": tool_history,
                    "messages": messages,
                }

            messages.append(response)

            # Check if LLM requested tool calls
            tool_calls = getattr(response, "tool_calls", None) or []
            if not tool_calls:
                # LLM concluded reasoning and produced its final response
                return {
                    "success": True,
                    "raw_text": response.content,
                    "tool_history": tool_history,
                    "iterations": iteration,
                    "messages": messages,
                }

            # Execute all requested tool calls
            for call in tool_calls:
                call_id = call.get("id", f"call_{iteration}")
                fn_name = call.get("name")
                fn_args = call.get("args", {})

                tool_fn = self.tool_registry.get(fn_name)
                if not tool_fn:
                    result = {
                        "error": f"Unknown tool: '{fn_name}'. Allowed tools: {list(self.tool_registry.keys())}"
                    }
                else:
                    try:
                        # Invoke Python tool with validated arguments
                        if not isinstance(fn_args, dict):
                            result = {"error": f"Tool arguments must be a dictionary, got: {type(fn_args)}"}
                        else:
                            result = tool_fn.invoke(fn_args) if hasattr(tool_fn, "invoke") else tool_fn(**fn_args)
                    except Exception as err:
                        result = {
                            "error": f"Tool execution failed for '{fn_name}': {type(err).__name__}: {str(err)}"
                        }

                tool_record = {"tool": fn_name, "args": fn_args, "result": result}
                tool_history.append(tool_record)

                messages.append(
                    ToolMessage(
                        content=json.dumps(result, default=str),
                        tool_call_id=call_id,
                        name=fn_name,
                    )
                )

        # Max iterations reached without completion
        return {
            "success": False,
            "error": f"Reached maximum allowed iterations ({limit}) without concluding.",
            "iterations": limit,
            "tool_history": tool_history,
            "messages": messages,
        }

    # =========================================================================
    #  2. PLANNING WORKFLOW (LLM-DRIVEN)
    # =========================================================================

    def plan_task(self, task_id: int) -> TaskPlanningRecommendation:
        """
        Evaluate candidate assignment for task_id using genuine LLM tool calling.
        Gemini decides which tools to invoke, compares candidate skills and workloads,
        and outputs a validated TaskPlanningRecommendation.
        """
        planning_prompt = (
            f"You are requested to evaluate and recommend candidate employee assignment for Task ID {task_id}.\n\n"
            "MANDATORY OPERATIONAL WORKFLOW:\n"
            f"1. Call `get_task_details` with task_id={task_id} to inspect task requirements, estimated hours, and deadline.\n"
            "2. Call `get_employees` to discover the personnel roster.\n"
            "3. For candidates, call `calculate_skill_match` and `calculate_workload`.\n"
            f"Pass task_id={task_id} to calculate_workload and check_availability so they evaluate the task's calendar window.\n"
            "Use reported remaining effort when available. Total booked estimates across future weeks are not this week's workload.\n"
            "4. Verify availability using `check_availability`.\n"
            "5. Compare candidates: Select the best fit with required skills and manageable workload. "
            "Never select an employee with overloaded workload (>90%) if a qualified available employee exists.\n"
            "6. If no employee has suitable skills, set recommendation_status='Not_Suitable'.\n"
            "7. If required task details (such as required skills) are missing from the database, set recommendation_status='Insufficient_Information'.\n"
            "8. Base all numbers strictly on tool results. Do not invent employee IDs or metrics.\n"
            "9. Output your final response strictly as a JSON object adhering to this schema:\n"
            "{\n"
            f'  "request_type": "task_planning",\n'
            f'  "task_id": {task_id},\n'
            '  "recommendation_status": "Recommended" | "Not_Suitable" | "Insufficient_Information",\n'
            '  "recommended_employee_id": <int or null>,\n'
            '  "recommended_employee_name": <string or null>,\n'
            '  "skill_match_percentage": <float or null>,\n'
            '  "workload_percentage": <float or null>,\n'
            '  "explanation": "<rationale citing tool metrics>",\n'
            '  "matching_skills": [<string>, ...],\n'
            '  "missing_skills": [<string>, ...],\n'
            '  "supporting_evidence": [<string>, ...],\n'
            '  "warnings": [<string>, ...],\n'
            '  "requires_manager_approval": true\n'
            "}\n"
        )

        loop_result = self.run_agent_loop(planning_prompt)

        # Handle agent loop failure (e.g. LLM API unavailable or max iterations reached)
        if not loop_result.get("success", False):
            err_msg = loop_result.get("error", "Unknown error during agent planning loop.")
            return TaskPlanningRecommendation(
                task_id=task_id,
                recommendation_status=RecommendationStatus.INSUFFICIENT_INFORMATION,
                explanation=f"Agent planning loop did not conclude successfully: {err_msg}",
                warnings=[err_msg],
                requires_manager_approval=True,
            )

        raw_text = loop_result.get("raw_text", "")
        try:
            data = extract_json_from_llm_response(raw_text)
            data["task_id"] = task_id
            data["request_type"] = "task_planning"
            data["requires_manager_approval"] = True
            return TaskPlanningRecommendation.model_validate(data)
        except Exception as e:
            return TaskPlanningRecommendation(
                task_id=task_id,
                recommendation_status=RecommendationStatus.INSUFFICIENT_INFORMATION,
                explanation=f"LLM produced unparseable or invalid structured output: {type(e).__name__}: {str(e)}",
                warnings=[f"Raw output parse failure: {raw_text[:150]}"],
                requires_manager_approval=True,
            )

    # =========================================================================
    #  3. MONITORING WORKFLOW (LLM-DRIVEN)
    # =========================================================================

    def monitor_task(self, task_id: int) -> TaskMonitoringReport:
        """
        Track task progress and assess delay risks using genuine LLM tool calling.
        Gemini decides which monitoring tools to call, analyzes schedule evidence,
        and outputs a validated TaskMonitoringReport.
        """
        monitoring_prompt = (
            f"You are requested to monitor progress and detect delay risks for Task ID {task_id}.\n\n"
            "MANDATORY OPERATIONAL WORKFLOW:\n"
            f"1. Call `get_task_details` with task_id={task_id} to retrieve current progress and deadline.\n"
            f"2. Call `calculate_expected_progress` with task_id={task_id} to compute the schedule timeline.\n"
            f"3. Call `detect_delay_risk` with task_id={task_id} to evaluate schedule gap and risk level.\n"
            "4. Analyze the evidence: Low risk (On_Track), Medium/High risk (Potential_Delay), or Critical risk (Actual_Delay if overdue).\n"
            "5. If deadline or start date is missing, set risk_status='Insufficient_Information'.\n"
            "6. Output your final response strictly as a JSON object adhering to this schema:\n"
            "{\n"
            f'  "request_type": "task_monitoring",\n'
            f'  "task_id": {task_id},\n'
            '  "actual_progress": <float>,\n'
            '  "expected_progress": <float or null>,\n'
            '  "progress_gap": <float or null>,\n'
            '  "risk_level": "Low" | "Medium" | "High" | "Critical",\n'
            '  "risk_status": "On_Track" | "Potential_Delay" | "Actual_Delay" | "Insufficient_Information",\n'
            '  "supporting_evidence": [<string>, ...],\n'
            '  "warnings": [<string>, ...],\n'
            '  "requires_problem_solving_review": <true if High or Critical, else false>\n'
            "}\n"
        )

        loop_result = self.run_agent_loop(monitoring_prompt)

        # Handle agent loop failure
        if not loop_result.get("success", False):
            err_msg = loop_result.get("error", "Unknown error during monitoring loop.")
            return TaskMonitoringReport(
                task_id=task_id,
                actual_progress=0.0,
                risk_level=RiskLevel.LOW,
                risk_status=RiskStatus.INSUFFICIENT_INFORMATION,
                supporting_evidence=[err_msg],
                warnings=[err_msg],
                requires_problem_solving_review=False,
            )

        raw_text = loop_result.get("raw_text", "")
        try:
            data = extract_json_from_llm_response(raw_text)
            data["task_id"] = task_id
            data["request_type"] = "task_monitoring"
            return TaskMonitoringReport.model_validate(data)
        except Exception as e:
            return TaskMonitoringReport(
                task_id=task_id,
                actual_progress=0.0,
                risk_level=RiskLevel.LOW,
                risk_status=RiskStatus.INSUFFICIENT_INFORMATION,
                supporting_evidence=[f"Failed to parse LLM response: {type(e).__name__}: {str(e)}"],
                warnings=[f"Raw output: {raw_text[:150]}"],
                requires_problem_solving_review=False,
            )

    # =========================================================================
    #  4. LANGGRAPH NODE ADAPTER (Functional State Delta)
    # =========================================================================

    def as_langgraph_node(self, state: OpsMindAgentState) -> Dict[str, Any]:
        """
        Standard LangGraph node interface.
        Reads request from state and returns state delta dictionary.
        Does NOT mutate the incoming state dictionary in place.
        """
        req_type = state.get("request_type", "plan_task")
        raw_task_id = state.get("task_id")

        if raw_task_id is None:
            return {
                "risk_detected": False,
                "requires_manager_approval": False,
            }

        try:
            task_id = int(raw_task_id)
        except (ValueError, TypeError):
            return {
                "risk_detected": False,
                "requires_manager_approval": False,
            }

        if req_type == "plan_task":
            plan = self.plan_task(task_id)
            return {
                "planning_recommendation": plan,
                "requires_manager_approval": plan.requires_manager_approval,
                "risk_detected": False,
            }

        elif req_type == "monitor_task":
            report = self.monitor_task(task_id)
            is_risky = report.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
            return {
                "monitoring_report": report,
                "risk_detected": is_risky,
                "requires_problem_solving": report.requires_problem_solving_review,
            }

        return {}
