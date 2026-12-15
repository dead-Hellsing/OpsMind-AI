"""
OpsMind AI — Structured Schemas & Pydantic Data Contracts
===========================================================
Defines strictly-validated Pydantic models for:
  - Planning outputs (task assignments, skill compatibility, workload checks)
  - Monitoring outputs (progress checks, delay detection, risk ratings)
  - Tool return models for deterministic serialization
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator


# ============================================================================
#  1. ENUMS
# ============================================================================

class Priority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class TaskStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    DELAYED = "delayed"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class RiskLevel(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class RecommendationStatus(str, Enum):
    RECOMMENDED = "Recommended"
    NOT_SUITABLE = "Not_Suitable"
    INSUFFICIENT_INFORMATION = "Insufficient_Information"
    ERROR = "Error"


class RiskStatus(str, Enum):
    ON_TRACK = "On_Track"
    POTENTIAL_DELAY = "Potential_Delay"
    ACTUAL_DELAY = "Actual_Delay"
    INSUFFICIENT_INFORMATION = "Insufficient_Information"


# ============================================================================
#  2. TOOL RESULT DATA MODELS
# ============================================================================

class SkillMatchResult(BaseModel):
    """Result returned by calculate_skill_match tool."""
    task_id: int
    employee_id: int
    matching_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    match_percentage: float = Field(ge=0.0, le=100.0)
    proficiencies: Dict[str, str] = Field(default_factory=dict)
    is_compatible: bool


class WorkloadResult(BaseModel):
    """Result returned by calculate_workload tool."""
    employee_id: int
    assigned_hours: float = Field(ge=0.0)
    weekly_capacity: float = Field(gt=0.0)
    remaining_capacity: float
    workload_percentage: float = Field(ge=0.0)
    status: str  # "available", "balanced", "overloaded", etc.
    active_tasks_count: int = Field(ge=0)


class AvailabilityResult(BaseModel):
    """Result returned by check_availability tool."""
    employee_id: int
    is_available: bool
    can_take_task: bool
    status: str
    remaining_hours: float
    requested_hours: Optional[float] = None
    reason: str


class DelayRiskResult(BaseModel):
    """Result returned by detect_delay_risk tool."""
    task_id: int
    actual_progress: float = Field(ge=0.0, le=100.0)
    expected_progress: Optional[float] = None
    progress_gap: Optional[float] = None  # expected - actual
    deadline: Optional[str] = None
    is_past_deadline: bool = False
    risk_level: RiskLevel
    risk_status: RiskStatus
    supporting_evidence: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


# ============================================================================
#  3. AGENT FINAL STRUCTURED OUTPUT SCHEMAS
# ============================================================================

class TaskPlanningRecommendation(BaseModel):
    """
    Final structured recommendation produced by the Operations Agent
    when planning and assigning a new or unassigned task.
    """
    request_type: str = Field(default="task_planning", description="Constant: task_planning")
    task_id: int = Field(description="ID of the task being evaluated")
    recommendation_status: RecommendationStatus = Field(
        description="Outcome of candidate search (Recommended, Not_Suitable, Insufficient_Information)"
    )
    recommended_employee_id: Optional[int] = Field(
        default=None, description="ID of the best employee, if one was found"
    )
    recommended_employee_name: Optional[str] = Field(
        default=None, description="Name of the recommended employee"
    )
    skill_match_percentage: Optional[float] = Field(
        default=None, ge=0.0, le=100.0, description="Skill compatibility score (0-100%)"
    )
    workload_percentage: Optional[float] = Field(
        default=None, ge=0.0, description="Current workload percentage of candidate"
    )
    explanation: str = Field(
        description="Comprehensive, evidence-based reasoning behind recommendation"
    )
    matching_skills: List[str] = Field(
        default_factory=list, description="Skills required by task that the candidate possesses"
    )
    missing_skills: List[str] = Field(
        default_factory=list, description="Skills required by task that the candidate lacks"
    )
    supporting_evidence: List[str] = Field(
        default_factory=list, description="Retrieved facts, hours, and metrics used in decision"
    )
    warnings: List[str] = Field(
        default_factory=list, description="Operational cautions (e.g. tight capacity, upcoming PTO)"
    )
    requires_manager_approval: bool = Field(
        default=True,
        description="Always True: Operations Agent advises, manager executes"
    )


class TaskMonitoringReport(BaseModel):
    """
    Final structured monitoring report produced by the Operations Agent
    when tracking task progress and detecting operational risks.
    """
    request_type: str = Field(default="task_monitoring", description="Constant: task_monitoring")
    task_id: int = Field(description="ID of the task evaluated")
    deadline: Optional[str] = Field(default=None, description="The observed ISO task deadline, if available")
    is_past_deadline: bool = Field(default=False, description="Whether the observed deadline is before today")
    actual_progress: float = Field(ge=0.0, le=100.0, description="Actual progress percentage (0-100)")
    expected_progress: Optional[float] = Field(
        default=None, description="Calculated expected progress based on schedule (0-100) or None"
    )
    progress_gap: Optional[float] = Field(
        default=None, description="Expected minus actual progress. Positive means behind schedule."
    )
    risk_level: RiskLevel = Field(
        description="Categorical risk: Low, Medium, High, or Critical"
    )
    risk_status: RiskStatus = Field(
        description="Status: On_Track, Potential_Delay, Actual_Delay, or Insufficient_Information"
    )
    supporting_evidence: List[str] = Field(
        default_factory=list, description="Concrete timeline, dates, and metrics backing assessment"
    )
    warnings: List[str] = Field(
        default_factory=list, description="Immediate operational risks or schedule bottlenecks"
    )
    requires_problem_solving_review: bool = Field(
        default=False, validate_default=True,
        description="True if risk is High or Critical, signaling handoff to Problem-Solving Agent"
    )

    @field_validator("requires_problem_solving_review", mode="before")
    def compute_problem_solving_need(cls, v, values):
        # Auto-flag for Problem-Solving handoff when risk is High or Critical
        risk = values.data.get("risk_level") if hasattr(values, "data") else None
        if risk in (RiskLevel.HIGH, RiskLevel.CRITICAL, "High", "Critical"):
            return True
        return v
