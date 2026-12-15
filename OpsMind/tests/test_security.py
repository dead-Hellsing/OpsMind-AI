"""
OpsMind AI — Phase 1 P0 Security Tests
========================================
Comprehensive verification of P0 Security fixes:
  Part A: API Key Privacy & Masking:
    - config.describe() reports ONLY 'CONFIGURED' or 'NOT SET'
    - Never prints key prefix, suffix, length, or partial tokens
    - Both configured and unconfigured states verified
  Part B: Hardened SQLite Read-Only Protection:
    - Normal SELECT queries accepted
    - Legitimate read-only CTE queries accepted
    - INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, REPLACE rejected
    - PRAGMA write and read operations rejected
    - ATTACH and DETACH rejected
    - Multiple statement chaining (semicolon injection) rejected
    - CTE write injection (WITH ... INSERT) rejected
    - SQLite engine-level authorizer verifies denial
    - Temporary test database used (never touches production/team data)
"""

import sys
import os
import sqlite3
import tempfile
from pathlib import Path

# Setup path
opsmind_root = Path(__file__).resolve().parent.parent
if str(opsmind_root) not in sys.path:
    sys.path.insert(0, str(opsmind_root))

from config import settings
from database.connection import (
    validate_read_only_query,
    read_only_authorizer,
    get_db_connection,
    execute_read_query,
)


# =============================================================================
# PART A: API KEY SECURITY TESTS
# =============================================================================

def test_api_key_privacy_when_configured():
    """Verify that describe() never reveals the key value, prefix, suffix, or length."""
    print("\n[Security Test 1] Verifying API key masking in config.describe()...")
    desc = settings.describe()
    status = desc["gemini_api_key"]

    # 1. Must be strictly "CONFIGURED" or "NOT SET"
    assert status in ("CONFIGURED", "NOT SET"), f"Expected 'CONFIGURED' or 'NOT SET', got '{status}'"

    # 2. Must never contain 'chars', 'starts with', '...', or digit counts
    forbidden_indicators = ["chars", "starts with", "...", "len", "AQ.", "AIza"]
    for ind in forbidden_indicators:
        assert ind not in status, f"Secret leakage detected in status: contains '{ind}'"

    print(f"  ✅ PASSED: API key status reported cleanly as '{status}' (zero tokens/length leaked).")


def test_api_key_privacy_when_not_set(monkeypatch=None):
    """Verify that when GEMINI_API_KEY is unset, status is strictly 'NOT SET'."""
    print("\n[Security Test 2] Verifying API key status when unset...")
    original_val = os.environ.get("GEMINI_API_KEY")
    try:
        os.environ["GEMINI_API_KEY"] = ""
        desc = settings.describe()
        assert desc["gemini_api_key"] == "NOT SET"
        print("  ✅ PASSED: Correctly reports 'NOT SET' without exceptions or leakage.")
    finally:
        if original_val is not None:
            os.environ["GEMINI_API_KEY"] = original_val


# =============================================================================
# PART B: DATABASE READ-ONLY SECURITY TESTS
# =============================================================================

def test_legitimate_select_and_cte_queries():
    """Verify that legitimate SELECT and read-only CTE queries are accepted."""
    print("\n[Security Test 3] Verifying legitimate SELECT and CTE queries...")
    valid_queries = [
        "SELECT * FROM employees",
        "SELECT id, name FROM employees WHERE availability = 'available'",
        "SELECT COUNT(*) FROM tasks",
        "WITH active_emp AS (SELECT id, name FROM employees) SELECT * FROM active_emp",
        "WITH t1 AS (SELECT id FROM tasks), t2 AS (SELECT id FROM employees) SELECT * FROM t1",
    ]

    for q in valid_queries:
        try:
            validate_read_only_query(q)
        except Exception as e:
            assert False, f"Legitimate query was wrongly rejected: {q} -> {e}"

    print(f"  ✅ PASSED: All {len(valid_queries)} legitimate read queries accepted.")


def test_forbidden_write_operations_rejected():
    """Verify that INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, REPLACE are blocked."""
    print("\n[Security Test 4] Verifying write operations are rejected...")
    forbidden = [
        "INSERT INTO employees (name) VALUES ('Hacker')",
        "UPDATE employees SET name = 'Compromised' WHERE id = 1",
        "DELETE FROM tasks WHERE id = 1",
        "DROP TABLE employees",
        "ALTER TABLE tasks ADD COLUMN backdoor TEXT",
        "CREATE TABLE secret (data TEXT)",
        "REPLACE INTO employees VALUES (1, 'Rogue')",
    ]

    for q in forbidden:
        try:
            validate_read_only_query(q)
            assert False, f"SECURITY HOLE: Failed to reject write query: {q}"
        except PermissionError as e:
            assert "Operations Agent security violation" in str(e)

    print(f"  ✅ PASSED: All {len(forbidden)} mutation operations rejected with PermissionError.")


def test_pragma_operations_rejected():
    """Verify that all PRAGMA queries (write and read) are rejected."""
    print("\n[Security Test 5] Verifying PRAGMA statements are rejected...")
    pragmas = [
        "PRAGMA user_version = 10",
        "PRAGMA writable_schema = ON",
        "PRAGMA table_info(employees)",
        "PRAGMA foreign_keys = OFF",
    ]

    for p in pragmas:
        try:
            validate_read_only_query(p)
            assert False, f"SECURITY HOLE: PRAGMA query allowed: {p}"
        except PermissionError as e:
            assert "Operations Agent security violation" in str(e)

    print(f"  ✅ PASSED: All {len(pragmas)} PRAGMA commands strictly rejected.")


def test_attach_detach_operations_rejected():
    """Verify that ATTACH and DETACH commands are rejected."""
    print("\n[Security Test 6] Verifying ATTACH and DETACH rejection...")
    admin_queries = [
        "ATTACH DATABASE ':memory:' AS shadow_db",
        "DETACH DATABASE shadow_db",
    ]

    for q in admin_queries:
        try:
            validate_read_only_query(q)
            assert False, f"SECURITY HOLE: Administrative query allowed: {q}"
        except PermissionError as e:
            assert "Operations Agent security violation" in str(e)

    print("  ✅ PASSED: ATTACH and DETACH statements successfully blocked.")


def test_multiple_sql_statements_rejected():
    """Verify that SQL statement chaining via semicolon is rejected."""
    print("\n[Security Test 7] Verifying statement chaining rejection...")
    chained = [
        "SELECT * FROM employees; DROP TABLE employees",
        "SELECT 1; SELECT 2",
        "SELECT * FROM tasks; INSERT INTO tasks VALUES (999, 'evil')",
    ]

    for q in chained:
        try:
            validate_read_only_query(q)
            assert False, f"SECURITY HOLE: Chained query allowed: {q}"
        except PermissionError as e:
            assert "Multiple SQL statements are strictly forbidden" in str(e)

    print("  ✅ PASSED: All multiple-statement injection attempts rejected.")


def test_cte_write_injection_rejected():
    """Verify that queries starting with WITH but executing a write are rejected."""
    print("\n[Security Test 8] Verifying CTE write injection rejection...")
    cte_writes = [
        "WITH cte AS (SELECT 1) INSERT INTO tasks VALUES (999, 'hacked')",
        "WITH cte AS (SELECT 1) UPDATE employees SET name = 'hacked'",
        "WITH cte AS (SELECT 1) DELETE FROM tasks",
    ]

    for q in cte_writes:
        try:
            validate_read_only_query(q)
            assert False, f"SECURITY HOLE: CTE write allowed: {q}"
        except PermissionError as e:
            assert "Forbidden SQL operations detected" in str(e)

    print("  ✅ PASSED: All write-carrying CTE variants rejected.")


def test_sqlite_engine_authorizer_and_ro_mode():
    """
    Creates an isolated temporary SQLite database file and verifies that
    the SQLite engine authorizer and mode=ro genuinely block writes at the C-level.
    """
    print("\n[Security Test 9] Testing SQLite Authorizer & mode=ro against isolated temporary DB...")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp_path = Path(tmp.name)

    try:
        # Populate temporary database using direct non-agent connection
        setup_conn = sqlite3.connect(str(tmp_path))
        setup_conn.execute("CREATE TABLE mock_staff (id INT, name TEXT)")
        setup_conn.execute("INSERT INTO mock_staff VALUES (1, 'Alice')")
        setup_conn.commit()
        setup_conn.close()

        # 1. Verify read works via execute_read_query
        rows = execute_read_query("SELECT * FROM mock_staff", custom_path=tmp_path)
        assert len(rows) == 1
        assert rows[0]["name"] == "Alice"

        # 2. Verify write is blocked by execute_read_query validation
        try:
            execute_read_query("INSERT INTO mock_staff VALUES (2, 'Bob')", custom_path=tmp_path)
            assert False, "execute_read_query failed to block INSERT"
        except PermissionError:
            pass  # Expected Layer 1 block

        # 3. Test Layer 2 (Authorizer) directly on connection
        with get_db_connection(read_only=True, custom_path=tmp_path) as ro_conn:
            # SELECT is allowed
            cursor = ro_conn.cursor()
            res = cursor.execute("SELECT name FROM mock_staff").fetchall()
            assert len(res) == 1

            # Engine-level authorizer denies write if executed directly
            try:
                cursor.execute("INSERT INTO mock_staff VALUES (3, 'Mallory')")
                assert False, "Authorizer failed to deny INSERT"
            except sqlite3.DatabaseError as e:
                assert "not authorized" in str(e)

            # Engine-level authorizer denies PRAGMA
            try:
                cursor.execute("PRAGMA user_version = 1")
                assert False, "Authorizer failed to deny PRAGMA"
            except sqlite3.DatabaseError as e:
                assert "not authorized" in str(e)

        print("  ✅ PASSED: SQLite Authorizer callback and URI mode=ro verified against real test DB.")

    finally:
        # Cleanup temporary database file
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass


# =============================================================================
# MAIN
# =============================================================================

def run_all_security_tests():
    print("=" * 68)
    print("  OpsMind AI — Phase 1 P0 Security Verification Suite")
    print("=" * 68)

    test_api_key_privacy_when_configured()
    test_api_key_privacy_when_not_set()
    test_legitimate_select_and_cte_queries()
    test_forbidden_write_operations_rejected()
    test_pragma_operations_rejected()
    test_pragma_operations_rejected()
    test_attach_detach_operations_rejected()
    test_multiple_sql_statements_rejected()
    test_cte_write_injection_rejected()
    test_sqlite_engine_authorizer_and_ro_mode()

    print("\n" + "=" * 68)
    print("  🎉 ALL 9 P0 SECURITY TESTS PASSED WITH ZERO FAILURES!")
    print("=" * 68)


if __name__ == "__main__":
    run_all_security_tests()
