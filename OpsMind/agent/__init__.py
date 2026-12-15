# OpsMind AI — Agent Package
# Lazy-loads OperationsAgent to prevent circular imports between tools and agent packages

from agent.schemas import (
    Priority,
    TaskStatus,
    RiskLevel,
    RecommendationStatus,
    RiskStatus,
    TaskPlanningRecommendation,
    TaskMonitoringReport,
)
from agent.prompts import OPERATIONS_AGENT_SYSTEM_PROMPT
from agent.state import OpsMindAgentState

__all__ = [
    "Priority",
    "TaskStatus",
    "RiskLevel",
    "RecommendationStatus",
    "RiskStatus",
    "TaskPlanningRecommendation",
    "TaskMonitoringReport",
    "OPERATIONS_AGENT_SYSTEM_PROMPT",
    "OpsMindAgentState",
    "OperationsAgent",
]


def __getattr__(name: str):
    if name == "OperationsAgent":
        from agent.operations_agent import OperationsAgent
        return OperationsAgent
    raise AttributeError(f"module 'agent' has no attribute '{name}'")
