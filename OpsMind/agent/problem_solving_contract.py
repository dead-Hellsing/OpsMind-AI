"""Input and output boundary for the team's Problem-Solving Agent."""
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

from agent.schemas import TaskMonitoringReport


class ProblemSolvingInput(BaseModel):
    task_id: int
    monitoring_report: TaskMonitoringReport
    task: dict[str, Any]
    assigned_employee: dict[str, Any] | None
    progress_history: list[dict[str, Any]]
    dependencies: list[dict[str, Any]]
    candidate_employees: list[dict[str, Any]]


class Cause(BaseModel):
    cause: str
    evidence: list[str] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class Reassign(BaseModel):
    action: Literal["REASSIGN"]
    from_employee_id: int = Field(gt=0)
    to_employee_id: int = Field(gt=0)


class ExtendDeadline(BaseModel):
    action: Literal["EXTEND_DEADLINE"]
    new_deadline: date


class SplitTask(BaseModel):
    action: Literal["SPLIT_TASK"]
    from_employee_id: int = Field(gt=0)
    to_employee_id: int = Field(gt=0)
    subtask_title: str = Field(min_length=1)
    delegated_scope: str = Field(min_length=1)
    retained_scope: str = Field(min_length=1)
    subtask_hours: float = Field(gt=0, allow_inf_nan=False)
    original_hours: float = Field(gt=0, allow_inf_nan=False)
    required_skills: dict[str, Annotated[int, Field(ge=1, le=5)]] = Field(min_length=1)

    def check_scope(self, task):
        labels = [v.strip().casefold() for v in (self.subtask_title, self.delegated_scope, self.retained_scope)]
        if not all(labels) or labels[1] == labels[2] or labels[0] == task["title"].strip().casefold():
            raise ValueError("Describe the delegated part and retained work separately.")
        if (self.original_hours != task["estimated_hours"] or self.subtask_hours >= self.original_hours
                or self.from_employee_id != task["assigned_to"] or self.to_employee_id == self.from_employee_id):
            raise ValueError("The split requires the current owner and hours, a different recipient, and a proper fraction of the work.")


PriorityValue = Literal["Low", "Medium", "High", "Critical"]


class ChangePriority(BaseModel):
    action: Literal["CHANGE_PRIORITY"]
    old_priority: PriorityValue
    new_priority: PriorityValue

    def check_scope(self, task):
        if self.old_priority != task["priority"] or self.new_priority == self.old_priority:
            raise ValueError("Use the current priority and a different proposed priority.")


ProposedAction = Annotated[Reassign | ExtendDeadline | SplitTask | ChangePriority, Field(discriminator="action")]


class ProblemSolvingOutput(BaseModel):
    task_id: int = Field(gt=0)
    diagnosis_summary: str = Field(min_length=1)
    causes: list[Cause] = Field(default_factory=list)
    uncertain: bool
    reasoning: str = Field(min_length=1)
    expected_impact: str | None = None
    confidence_score: float | None = Field(default=None, ge=0, le=1)
    proposed_action: ProposedAction | None = None
    requires_manager_approval: Literal[True] = True

    @model_validator(mode="after")
    def require_evidence_for_an_action(self):
        if self.proposed_action is not None and not self.causes:
            raise ValueError("An actionable proposal needs a cause backed by evidence.")
        return self
