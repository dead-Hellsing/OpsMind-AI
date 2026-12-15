"""
OpsMind AI — Tools Registry & Manifest
========================================
Exports all 9 operational tools for the Operations Agent.
"""

from tools.task_tools import get_task_details
from tools.employee_tools import get_employees, get_employee_skills, get_employee_tasks
from tools.planning_tools import calculate_skill_match, calculate_workload, check_availability
from tools.monitoring_tools import calculate_expected_progress, detect_delay_risk

OPERATIONS_AGENT_TOOLS = [
    # Task Information
    get_task_details,
    # Employee Information
    get_employees,
    get_employee_skills,
    get_employee_tasks,
    # Planning Calculations
    calculate_skill_match,
    calculate_workload,
    check_availability,
    # Monitoring Calculations
    calculate_expected_progress,
    detect_delay_risk,
]

TOOL_REGISTRY = {t.name: t for t in OPERATIONS_AGENT_TOOLS}

__all__ = [
    "get_task_details",
    "get_employees",
    "get_employee_skills",
    "get_employee_tasks",
    "calculate_skill_match",
    "calculate_workload",
    "check_availability",
    "calculate_expected_progress",
    "detect_delay_risk",
    "OPERATIONS_AGENT_TOOLS",
    "TOOL_REGISTRY",
]
