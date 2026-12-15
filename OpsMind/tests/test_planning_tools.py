"""
OpsMind AI — Planning Tools Unit Tests
========================================
Implements Tests 1 through 5 from the project specification:
  - Test 1: Employee has all required skills and low workload (Alice -> strong candidate)
  - Test 2: Employee has excellent skills but very high workload (Bob -> high workload flagged)
  - Test 3: Employee has missing required skills (Charlie -> missing skills identified)
  - Test 4: No employee is suitable (Task 102 Quantum -> no matching candidate)
  - Test 5: Required information is missing (Task 103 -> missing skills & hours handled)
"""

import sys
from pathlib import Path

# Setup path
opsmind_root = Path(__file__).resolve().parent.parent
if str(opsmind_root) not in sys.path:
    sys.path.insert(0, str(opsmind_root))

from tools.task_tools import get_task_details
from tools.employee_tools import get_employees, get_employee_skills
from tools.planning_tools import calculate_skill_match, calculate_workload, check_availability
from database.repositories import get_task_repository, get_employee_repository


# ─────────────────────────────────────────────────────────────────────────────
# Test 1: Employee with all required skills and low workload
# ─────────────────────────────────────────────────────────────────────────────
def test_1_strong_candidate_skill_and_workload():
    """
    Task 101 requires ["Python", "Machine Learning"].
    Alice (emp 1) has Python (Expert) and ML (Advanced) with only 10h/40h (25% workload).
    Expected: 100% skill match, low workload, fully available.
    """
    print("\n[Test 1] Candidate with full skills and low workload (Alice)...")
    skill_match = calculate_skill_match.invoke({"task_id": 101, "employee_id": 1})
    workload = calculate_workload.invoke({"employee_id": 1})
    availability = check_availability.invoke({"employee_id": 1, "required_hours": 30.0})

    assert skill_match["match_percentage"] == 100.0, f"Expected 100%, got {skill_match['match_percentage']}"
    assert len(skill_match["missing_skills"]) == 0
    assert "Python" in skill_match["matching_skills"]
    assert "Machine Learning" in skill_match["matching_skills"]
    assert skill_match["is_compatible"] is True

    assert workload["workload_percentage"] == 25.0
    assert workload["status"] == "available"
    assert workload["remaining_capacity"] == 30.0

    assert availability["can_take_task"] is True
    print("  ✅ PASSED: Alice is confirmed as an ideal candidate (100% match, 25% workload, can take 30h task).")


# ─────────────────────────────────────────────────────────────────────────────
# Test 2: Employee with excellent skills but very high workload
# ─────────────────────────────────────────────────────────────────────────────
def test_2_skilled_but_overloaded_employee():
    """
    Bob (emp 2) has Python (Expert) and ML (Expert).
    However, Bob has 38h/40h assigned (95% workload -> overloaded).
    Expected: 100% skill match, but workload calculation identifies overloaded status
    and availability check rejects assignment.
    """
    print("\n[Test 2] Highly skilled candidate with excessive workload (Bob)...")
    skill_match = calculate_skill_match.invoke({"task_id": 101, "employee_id": 2})
    workload = calculate_workload.invoke({"employee_id": 2})
    availability = check_availability.invoke({"employee_id": 2, "required_hours": 30.0})

    assert skill_match["match_percentage"] == 100.0, "Bob has the skills"
    assert workload["workload_percentage"] == 95.0
    assert workload["status"] == "overloaded"

    assert availability["can_take_task"] is False, "Overloaded employee must not be cleared for new task"
    assert availability["is_available"] is False
    print("  ✅ PASSED: Bob has skills (100%) but workload check correctly blocks assignment (95% workload).")


# ─────────────────────────────────────────────────────────────────────────────
# Test 3: Employee with missing required skills
# ─────────────────────────────────────────────────────────────────────────────
def test_3_missing_required_skills():
    """
    Task 101 requires ["Python", "Machine Learning"].
    Charlie (emp 3) has SQL, PostgreSQL, Database Design.
    Expected: missing skills identified, match percentage = 0%, is_compatible = False.
    """
    print("\n[Test 3] Candidate missing required skills (Charlie)...")
    skill_match = calculate_skill_match.invoke({"task_id": 101, "employee_id": 3})

    assert skill_match["match_percentage"] == 0.0
    assert set(skill_match["missing_skills"]) == {"Python", "Machine Learning"}
    assert skill_match["is_compatible"] is False
    print("  ✅ PASSED: Charlie correctly flagged as incompatible (missing: Python, Machine Learning).")


# ─────────────────────────────────────────────────────────────────────────────
# Test 4: No employee is suitable
# ─────────────────────────────────────────────────────────────────────────────
def test_4_no_suitable_employee():
    """
    Task 102 requires Quantum Computing and Qiskit.
    None of the 4 employees possess these skills.
    Expected: all candidates have 0% match, no candidate passes compatibility.
    """
    print("\n[Test 4] Task where no employee is suitable (Task 102 - Quantum)...")
    emp_repo = get_employee_repository()
    all_employees = emp_repo.get_all()

    suitable_candidates = []
    for emp in all_employees:
        sm = calculate_skill_match.invoke({"task_id": 102, "employee_id": emp["id"]})
        if sm["is_compatible"] and sm["match_percentage"] > 50.0:
            suitable_candidates.append(emp["id"])

    assert len(suitable_candidates) == 0, f"Expected 0 candidates, found: {suitable_candidates}"
    print("  ✅ PASSED: No candidate found with required quantum skills across company roster.")


# ─────────────────────────────────────────────────────────────────────────────
# Test 5: Required information is missing
# ─────────────────────────────────────────────────────────────────────────────
def test_5_missing_required_information():
    """
    Task 103 has empty required_skills and 0 estimated hours.
    Expected: calculate_skill_match returns warning and notes missing data.
    """
    print("\n[Test 5] Task with missing requirement details (Task 103)...")
    task_details = get_task_details.invoke({"task_id": 103})
    assert len(task_details["required_skills"]) == 0
    assert task_details["estimated_hours"] == 0.0

    skill_match = calculate_skill_match.invoke({"task_id": 103, "employee_id": 1})
    assert "warning" in skill_match
    assert "insufficient requirement data" in skill_match["warning"].lower()
    print("  ✅ PASSED: Missing task skills and duration correctly detected and surfaced as warning.")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 65)
    print("  OpsMind AI — Planning Tools Test Suite (Tests 1 - 5)")
    print("=" * 65)

    test_1_strong_candidate_skill_and_workload()
    test_2_skilled_but_overloaded_employee()
    test_3_missing_required_skills()
    test_4_no_suitable_employee()
    test_5_missing_required_information()

    print("\n" + "=" * 65)
    print("  🎉 ALL 5 PLANNING TOOL TESTS PASSED!")
    print("=" * 65)
