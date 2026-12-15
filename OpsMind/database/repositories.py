"""
OpsMind AI — Data Repositories & Modular Storage Interface
============================================================
Defines the repository contracts for Tasks and Employees.

Architectural Design:
  - Interface-First: The agent depends solely on abstract repository interfaces.
  - SQLite Implementation: Connects to real tables once the schema is supplied.
  - Mock Implementation: Fully functional in-memory repository with realistic test cases
    covering all edge cases specified in project requirements (overloaded staff,
    missing skills, deadline passed, insufficient information).
  - Factory: `get_repositories()` dynamically binds SQLite if DB exists, else Mock.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta
from database.connection import get_resolved_db_path, execute_read_query


# ============================================================================
#  1. ABSTRACT REPOSITORY INTERFACES
# ============================================================================

class TaskRepositoryInterface(ABC):
    """Abstract contract for task data access."""

    @abstractmethod
    def get_by_id(self, task_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve full details of a specific task."""
        pass

    @abstractmethod
    def get_all(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve all tasks, optionally filtered by status."""
        pass

    @abstractmethod
    def get_by_assignee(self, employee_id: int) -> List[Dict[str, Any]]:
        """Retrieve all active tasks currently assigned to an employee."""
        pass


class EmployeeRepositoryInterface(ABC):
    """Abstract contract for employee and skill data access."""

    @abstractmethod
    def get_by_id(self, employee_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve employee basic info, weekly capacity, and status."""
        pass

    @abstractmethod
    def get_all(self, available_only: bool = False) -> List[Dict[str, Any]]:
        """Retrieve list of employees."""
        pass

    @abstractmethod
    def get_skills(self, employee_id: int) -> Dict[str, Any]:
        """
        Retrieve employee skills with proficiency ratings.
        Returns:
          {
            "employee_id": 1,
            "skills": ["Python", "SQL"],
            "proficiencies": {"Python": "Expert", "SQL": "Intermediate"}
          }
        """
        pass


# ============================================================================
#  2. REAL SQLITE REPOSITORIES (Modular & Parameterized)
# ============================================================================

class SQLiteTaskRepository(TaskRepositoryInterface):
    @staticmethod
    def _adapt(task):
        task["progress_pct"] = task["progress_percent"]
        task["status"] = task["status"].lower().replace(" ", "_")
        levels = execute_read_query(
            """SELECT s.name, ts.required_level FROM Task_Skills ts
               JOIN Skills s ON s.id = ts.skill_id WHERE ts.task_id = ?""",
            (task["id"],),
        )
        task["required_skill_levels"] = {row["name"]: row["required_level"] for row in levels}
        task["required_skills"] = list(task["required_skill_levels"])
        effort = execute_read_query("SELECT remaining_hours FROM Task_Effort WHERE task_id=?", (task["id"],))
        task["remaining_hours"] = effort[0]["remaining_hours"] if effort else None
        return task

    def get_by_id(self, task_id: int):
        rows = execute_read_query("SELECT * FROM Tasks WHERE id = ?", (task_id,))
        return self._adapt(rows[0]) if rows else None

    def get_all(self, status=None):
        if status:
            status = "pending" if status == "not_started" else status.replace("_", " ")
            rows = execute_read_query("SELECT * FROM Tasks WHERE lower(status) = lower(?)", (status,))
        else:
            rows = execute_read_query("SELECT * FROM Tasks")
        return [self._adapt(row) for row in rows]

    def get_by_assignee(self, employee_id: int):
        rows = execute_read_query(
            "SELECT * FROM Tasks WHERE assigned_to = ? AND status IN ('In Progress', 'Delayed', 'Blocked')",
            (employee_id,),
        )
        return [self._adapt(row) for row in rows]


class SQLiteEmployeeRepository(EmployeeRepositoryInterface):
    @staticmethod
    def _adapt(employee):
        employee["weekly_capacity"] = employee["max_capacity_hours"]
        employee["assigned_hours"] = employee["current_workload_hours"]
        employee["availability"] = "available" if employee["status"] == "Active" else "unavailable"
        return employee

    def get_by_id(self, employee_id: int):
        rows = execute_read_query("SELECT * FROM Employees WHERE id = ?", (employee_id,))
        return self._adapt(rows[0]) if rows else None

    def get_all(self, available_only=False):
        query = "SELECT * FROM Employees WHERE status = 'Active'" if available_only else "SELECT * FROM Employees"
        return [self._adapt(row) for row in execute_read_query(query)]

    def get_skills(self, employee_id: int):
        rows = execute_read_query(
            """SELECT s.name, es.proficiency_level FROM Employee_Skills es
               JOIN Skills s ON s.id = es.skill_id WHERE es.employee_id = ?""",
            (employee_id,),
        )
        levels = {row["name"]: row["proficiency_level"] for row in rows}
        return {"employee_id": employee_id, "skills": list(levels), "proficiencies": levels}


# ============================================================================
#  3. MOCK REPOSITORIES (Realistic Test Scenarios)
# ============================================================================

class MockTaskRepository(TaskRepositoryInterface):
    """
    In-memory mock repository providing test cases matching the project specifications.
    """

    def __init__(self):
        today = date.today()
        self._tasks: Dict[int, Dict[str, Any]] = {
            # Task 101: ML Pipeline task for Planning tests
            101: {
                "id": 101,
                "project_id": 1,
                "title": "Develop Machine Learning Model",
                "description": "Train, evaluate, and serialize customer churn model.",
                "required_skills": ["Python", "Machine Learning"],
                "estimated_hours": 30.0,
                "priority": "High",
                "status": "not_started",
                "assigned_to": None,
                "progress_pct": 0,
                "start_date": (today - timedelta(days=2)).isoformat(),
                "deadline": (today + timedelta(days=10)).isoformat(),
            },
            # Task 102: Task with niche required skills (for no-match test)
            102: {
                "id": 102,
                "project_id": 1,
                "title": "Quantum Algorithm Optimization",
                "description": "Design quantum circuit for portfolio optimization.",
                "required_skills": ["Quantum Computing", "Qiskit"],
                "estimated_hours": 40.0,
                "priority": "Critical",
                "status": "not_started",
                "assigned_to": None,
                "progress_pct": 0,
                "start_date": today.isoformat(),
                "deadline": (today + timedelta(days=14)).isoformat(),
            },
            # Task 103: Missing required info (missing skills, unknown hours)
            103: {
                "id": 103,
                "project_id": 1,
                "title": "Vague Exploratory Task",
                "description": "Investigate general performance.",
                "required_skills": [],  # missing skills
                "estimated_hours": 0.0,  # missing duration
                "priority": "Low",
                "status": "not_started",
                "assigned_to": None,
                "progress_pct": 0,
                "start_date": None,
                "deadline": None,
            },
            # Task 201: Monitoring test — On Track (Low Risk)
            # Started 5 days ago, deadline in 5 days (total 10 days). 50% time elapsed. Actual: 55%.
            201: {
                "id": 201,
                "project_id": 2,
                "title": "User Authentication Service",
                "description": "Implement JWT-based auth flow.",
                "required_skills": ["Python", "FastAPI"],
                "estimated_hours": 10.0,
                "priority": "High",
                "status": "in_progress",
                "assigned_to": 1,  # Alice: 10h / 40h = 25% workload
                "progress_pct": 55,
                "start_date": (today - timedelta(days=5)).isoformat(),
                "deadline": (today + timedelta(days=5)).isoformat(),
            },
            # Task 202: Monitoring test — Significant Delay (High Risk)
            # Started 8 days ago, deadline in 2 days (total 10 days). 80% time elapsed. Actual: 25%.
            202: {
                "id": 202,
                "project_id": 2,
                "title": "Database Migration Script",
                "description": "Migrate customer records to PostgreSQL.",
                "required_skills": ["SQL", "Database Design"],
                "estimated_hours": 15.0,
                "priority": "High",
                "status": "in_progress",
                "assigned_to": 3,  # Charlie
                "progress_pct": 25,
                "start_date": (today - timedelta(days=8)).isoformat(),
                "deadline": (today + timedelta(days=2)).isoformat(),
            },
            # Task 203: Monitoring test — Deadline Passed & Incomplete (Critical Risk / Actual Delay)
            # Deadline was 3 days ago. Actual progress: 70%.
            203: {
                "id": 203,
                "project_id": 2,
                "title": "Payment Gateway Integration",
                "description": "Integrate Stripe webhooks.",
                "required_skills": ["Python", "API Integration"],
                "estimated_hours": 38.0,
                "priority": "Critical",
                "status": "delayed",
                "assigned_to": 2,  # Bob: 38h / 40h = 95% workload (overloaded)
                "progress_pct": 70,
                "start_date": (today - timedelta(days=15)).isoformat(),
                "deadline": (today - timedelta(days=3)).isoformat(),  # Past deadline
            },
            # Task 204: Monitoring test — Missing Schedule Dates (Insufficient Info)
            204: {
                "id": 204,
                "project_id": 2,
                "title": "Internal Documentation",
                "description": "Document system architecture.",
                "required_skills": ["Technical Writing"],
                "estimated_hours": 15.0,
                "priority": "Low",
                "status": "in_progress",
                "assigned_to": 4,  # Diana
                "progress_pct": 10,
                "start_date": None,  # Missing start
                "deadline": None,    # Missing deadline
            },
        }

    def get_by_id(self, task_id: int) -> Optional[Dict[str, Any]]:
        return self._tasks.get(task_id)

    def get_all(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        if status:
            return [t for t in self._tasks.values() if t["status"] == status]
        return list(self._tasks.values())

    def get_by_assignee(self, employee_id: int) -> List[Dict[str, Any]]:
        return [
            t for t in self._tasks.values()
            if t["assigned_to"] == employee_id and t["status"] != "completed"
        ]


class MockEmployeeRepository(EmployeeRepositoryInterface):
    """
    In-memory mock employee repository covering diverse skills, capacities, and workloads.
    """

    def __init__(self):
        self._employees: Dict[int, Dict[str, Any]] = {
            # Employee 1: Alice — High skills in Python & ML, LOW workload (ideal candidate for Task 101)
            1: {
                "id": 1,
                "name": "Alice Johnson",
                "role": "Data Scientist",
                "weekly_capacity": 40.0,
                "assigned_hours": 10.0,  # 25% workload -> Available
                "availability": "available",
                "skills": ["Python", "Machine Learning", "FastAPI", "SQL"],
                "proficiencies": {
                    "Python": "Expert",
                    "Machine Learning": "Advanced",
                    "FastAPI": "Intermediate",
                    "SQL": "Intermediate"
                }
            },
            # Employee 2: Bob — Highly skilled in ML, but OVERLOADED (38 / 40 hours = 95%)
            # Should NOT be selected over Alice despite excellent skills!
            2: {
                "id": 2,
                "name": "Bob Smith",
                "role": "Senior ML Engineer",
                "weekly_capacity": 40.0,
                "assigned_hours": 38.0,  # 95% workload -> Overloaded
                "availability": "overloaded",
                "skills": ["Python", "Machine Learning", "Deep Learning", "Docker"],
                "proficiencies": {
                    "Python": "Expert",
                    "Machine Learning": "Expert",
                    "Deep Learning": "Advanced",
                    "Docker": "Intermediate"
                }
            },
            # Employee 3: Charlie — Backend Developer with MISSING skills for ML tasks
            3: {
                "id": 3,
                "name": "Charlie Davis",
                "role": "Backend Engineer",
                "weekly_capacity": 40.0,
                "assigned_hours": 15.0,  # 37.5% workload
                "availability": "available",
                "skills": ["SQL", "PostgreSQL", "Database Design", "Node.js"],
                "proficiencies": {
                    "SQL": "Advanced",
                    "PostgreSQL": "Advanced",
                    "Database Design": "Expert",
                    "Node.js": "Intermediate"
                }
            },
            # Employee 4: Diana — Full Stack, moderate workload (50%)
            4: {
                "id": 4,
                "name": "Diana Prince",
                "role": "Full Stack Engineer",
                "weekly_capacity": 40.0,
                "assigned_hours": 20.0,  # 50% workload
                "availability": "available",
                "skills": ["Python", "React", "TypeScript", "HTML/CSS"],
                "proficiencies": {
                    "Python": "Intermediate",
                    "React": "Advanced",
                    "TypeScript": "Advanced"
                }
            }
        }

    def get_by_id(self, employee_id: int) -> Optional[Dict[str, Any]]:
        return self._employees.get(employee_id)

    def get_all(self, available_only: bool = False) -> List[Dict[str, Any]]:
        if available_only:
            return [e for e in self._employees.values() if e["availability"] == "available"]
        return list(self._employees.values())

    def get_skills(self, employee_id: int) -> Dict[str, Any]:
        emp = self.get_by_id(employee_id)
        if not emp:
            return {"employee_id": employee_id, "skills": [], "proficiencies": {}}
        return {
            "employee_id": employee_id,
            "skills": emp.get("skills", []),
            "proficiencies": emp.get("proficiencies", {})
        }


# ============================================================================
#  4. REPOSITORY FACTORY
# ============================================================================

_task_repo_instance: Optional[TaskRepositoryInterface] = None
_employee_repo_instance: Optional[EmployeeRepositoryInterface] = None


def get_task_repository(force_mock: bool = False) -> TaskRepositoryInterface:
    """Returns task repository (SQLite if DB exists and not force_mock, else Mock)."""
    global _task_repo_instance
    if force_mock:
        return MockTaskRepository()
    if _task_repo_instance is None:
        db_file = get_resolved_db_path()
        if db_file.exists():
            _task_repo_instance = SQLiteTaskRepository()
        else:
            _task_repo_instance = MockTaskRepository()
    return _task_repo_instance


def get_employee_repository(force_mock: bool = False) -> EmployeeRepositoryInterface:
    """Returns employee repository (SQLite if DB exists and not force_mock, else Mock)."""
    global _employee_repo_instance
    if force_mock:
        return MockEmployeeRepository()
    if _employee_repo_instance is None:
        db_file = get_resolved_db_path()
        if db_file.exists():
            _employee_repo_instance = SQLiteEmployeeRepository()
        else:
            _employee_repo_instance = MockEmployeeRepository()
    return _employee_repo_instance


def set_custom_repositories(
    task_repo: Optional[TaskRepositoryInterface] = None,
    employee_repo: Optional[EmployeeRepositoryInterface] = None
):
    """Allows test fixtures to inject custom or isolated mock repositories."""
    global _task_repo_instance, _employee_repo_instance
    if task_repo is not None:
        _task_repo_instance = task_repo
    if employee_repo is not None:
        _employee_repo_instance = employee_repo
