"""
OpsMind AI — Monitoring Tools Unit Tests
==========================================
Implements Tests 6 through 9 from the project specification:
  - Test 6: Actual progress matches expected progress (Task 201 -> Low risk / On Track)
  - Test 7: Actual progress significantly below expected progress (Task 202 -> High risk)
  - Test 8: Task deadline has passed and task is incomplete (Task 203 -> Critical risk / Actual Delay)
  - Test 9: Insufficient schedule information (Task 204 -> Insufficient Information status)
"""

import sys
from pathlib import Path

# Setup path
opsmind_root = Path(__file__).resolve().parent.parent
if str(opsmind_root) not in sys.path:
    sys.path.insert(0, str(opsmind_root))

from tools.monitoring_tools import calculate_expected_progress, detect_delay_risk
from agent.schemas import RiskLevel, RiskStatus


# ─────────────────────────────────────────────────────────────────────────────
# Test 6: Actual progress matches expected progress (Low Risk)
# ─────────────────────────────────────────────────────────────────────────────
def test_6_on_track_low_risk():
    """
    Task 201: Started 5 days ago, deadline in 5 days (50% expected).
    Actual progress: 55%.
    Expected: Low risk, On_Track status, progress gap <= 0%.
    """
    print("\n[Test 6] Actual progress matches or exceeds expected progress (Task 201)...")
    schedule = calculate_expected_progress.invoke({"task_id": 201})
    assert schedule["expected_progress"] == 50.0

    risk = detect_delay_risk.invoke({"task_id": 201})
    assert risk["risk_level"] == RiskLevel.LOW.value
    assert risk["risk_status"] == RiskStatus.ON_TRACK.value
    assert risk["progress_gap"] <= 0.0  # ahead by 5%
    assert risk["is_past_deadline"] is False
    print(f"  ✅ PASSED: Expected 50%, actual 55% -> Risk: {risk['risk_level']}, Status: {risk['risk_status']}")


# ─────────────────────────────────────────────────────────────────────────────
# Test 7: Actual progress significantly below expected progress (High Risk)
# ─────────────────────────────────────────────────────────────────────────────
def test_7_significant_progress_lag_high_risk():
    """
    Task 202: Started 8 days ago, deadline in 2 days (80% expected).
    Actual progress: 25%.
    Progress gap: 80 - 25 = 55% (gap > 30%).
    Expected: High risk, Potential_Delay status.
    """
    print("\n[Test 7] Actual progress significantly below expected progress (Task 202)...")
    schedule = calculate_expected_progress.invoke({"task_id": 202})
    assert schedule["expected_progress"] == 80.0

    risk = detect_delay_risk.invoke({"task_id": 202})
    assert risk["risk_level"] == RiskLevel.HIGH.value
    assert risk["risk_status"] == RiskStatus.POTENTIAL_DELAY.value
    assert risk["progress_gap"] == 55.0
    assert len(risk["warnings"]) > 0
    print(f"  ✅ PASSED: Expected 80%, actual 25% (gap: 55%) -> Risk: {risk['risk_level']}, Status: {risk['risk_status']}")


# ─────────────────────────────────────────────────────────────────────────────
# Test 8: Task deadline has passed and task is incomplete (Critical / Actual Delay)
# ─────────────────────────────────────────────────────────────────────────────
def test_8_overdue_task_critical_delay():
    """
    Task 203: Deadline was 3 days ago. Actual progress: 70%.
    Expected: Critical risk, Actual_Delay status, is_past_deadline = True.
    """
    print("\n[Test 8] Overdue task with incomplete progress (Task 203)...")
    risk = detect_delay_risk.invoke({"task_id": 203})

    assert risk["risk_level"] == RiskLevel.CRITICAL.value
    assert risk["risk_status"] == RiskStatus.ACTUAL_DELAY.value
    assert risk["is_past_deadline"] is True
    assert risk["actual_progress"] == 70.0
    assert any("CRITICAL: Task is overdue" in w for w in risk["warnings"])
    print(f"  ✅ PASSED: Overdue by 3 days at 70% -> Risk: {risk['risk_level']}, Status: {risk['risk_status']}")


# ─────────────────────────────────────────────────────────────────────────────
# Test 9: Insufficient schedule information
# ─────────────────────────────────────────────────────────────────────────────
def test_9_missing_schedule_dates_insufficient_info():
    """
    Task 204: Missing start_date and deadline.
    Expected: Expected progress is None, Risk status is Insufficient_Information.
    Must not invent a risk rating!
    """
    print("\n[Test 9] Missing schedule dates (Task 204)...")
    schedule = calculate_expected_progress.invoke({"task_id": 204})
    assert schedule["expected_progress"] is None
    assert schedule["status"] == "insufficient_information"

    risk = detect_delay_risk.invoke({"task_id": 204})
    assert risk["risk_status"] == RiskStatus.INSUFFICIENT_INFORMATION.value
    assert risk["expected_progress"] is None
    assert risk["progress_gap"] is None
    assert any("Insufficient schedule data" in w for w in risk["warnings"])
    print(f"  ✅ PASSED: Missing timeline dates handled honestly -> Status: {risk['risk_status']}")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 65)
    print("  OpsMind AI — Monitoring Tools Test Suite (Tests 6 - 9)")
    print("=" * 65)

    test_6_on_track_low_risk()
    test_7_significant_progress_lag_high_risk()
    test_8_overdue_task_critical_delay()
    test_9_missing_schedule_dates_insufficient_info()

    print("\n" + "=" * 65)
    print("  🎉 ALL 4 MONITORING TOOL TESTS PASSED!")
    print("=" * 65)
