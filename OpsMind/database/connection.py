"""
OpsMind AI — Database Connection & Hardened Access Layer
==========================================================
Provides modular, thread-safe SQLite connection management with defense-in-depth
read-only security guarantees.

Security Architecture (3 Defense Layers):
  Layer 1 - Query Pre-validation (validate_read_only_query):
    - Rejects empty queries or multiple statement chaining (semicolon injection).
    - Requires queries to start with SELECT or WITH.
    - Explicitly blocks forbidden mutation keywords:
      INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, REPLACE, ATTACH, DETACH, PRAGMA, etc.
    - Inspects CTEs to prevent write-carrying WITH statements.
  Layer 2 - SQLite Engine Authorizer Callback (set_authorizer):
    - Whitelists only SQLITE_SELECT, SQLITE_READ, and SQLITE_FUNCTION.
    - Denies every write, schema modification, table alteration, or PRAGMA at the C-engine level.
  Layer 3 - SQLite URI Read-Only Mode (?mode=ro):
    - Connects to database files with mode=ro, enforcing OS/filesystem-level read-only locks.
"""

import sqlite3
import os
import re
from pathlib import Path
from typing import Generator, Any, List, Tuple, Optional
from contextlib import contextmanager

from config import settings


def get_resolved_db_path() -> Path:
    """
    Resolve the SQLite database path relative to project root or absolute.
    """
    db_path_str = settings.database_path
    p = Path(db_path_str)
    if not p.is_absolute():
        # Resolve relative to the opsmind/ directory
        base_dir = Path(__file__).resolve().parent.parent
        p = (base_dir / p).resolve()
    return p


def read_only_authorizer(action_code: int, arg1: Any, arg2: Any, db_name: Any, trigger_name: Any) -> int:
    """
    SQLite authorizer callback enforcing strict read-only execution.

    Permitted Actions:
      - SQLITE_SELECT (21): Read queries
      - SQLITE_READ (20): Column reads
      - SQLITE_FUNCTION (31): Scalar functions (COUNT, LOWER, etc.)

    Denied Actions:
      - All INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, ATTACH, DETACH, PRAGMA, etc.
    """
    if action_code in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def validate_read_only_query(query: str) -> None:
    """
    Validates that a SQL query is strictly a single, read-only statement.

    Raises PermissionError if:
      - Query is empty.
      - Query attempts statement chaining (semicolon).
      - Query does not begin with SELECT or WITH.
      - Query contains forbidden mutation keywords (INSERT, UPDATE, DELETE, PRAGMA, ATTACH, etc.).
    """
    if not query or not query.strip():
        raise PermissionError("Operations Agent security violation: Query cannot be empty.")

    clean = query.strip()

    # Reject statement chaining: check for semicolons before the query end
    query_without_trailing_semicolon = clean.rstrip(";")
    if ";" in query_without_trailing_semicolon:
        raise PermissionError(
            "Operations Agent security violation: Multiple SQL statements are strictly forbidden."
        )

    # Must start with SELECT or WITH (for read-only CTEs)
    upper_query = clean.upper()
    if not (upper_query.startswith("SELECT") or upper_query.startswith("WITH")):
        raise PermissionError(
            f"Operations Agent security violation: Only SELECT and read-only WITH queries are permitted. Attempted: {clean[:40]}"
        )

    # Reject any administrative, write, or mutation keywords anywhere in query
    forbidden_keywords = {
        "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
        "REPLACE", "ATTACH", "DETACH", "PRAGMA", "VACUUM", "REINDEX",
        "GRANT", "REVOKE", "TRANSACTION", "COMMIT", "ROLLBACK", "SAVEPOINT",
    }

    tokens = set(re.findall(r"\b[A-Z_]+\b", upper_query))
    found_forbidden = tokens.intersection(forbidden_keywords)
    if found_forbidden:
        raise PermissionError(
            f"Operations Agent security violation: Forbidden SQL operations detected: {sorted(found_forbidden)}. Write operations are strictly blocked."
        )


@contextmanager
def get_db_connection(
    read_only: bool = True,
    custom_path: Optional[Path] = None,
) -> Generator[sqlite3.Connection, None, None]:
    """
    Context manager yielding a hardened SQLite connection.

    Args:
        read_only: When True, opens connection with SQLite URI read-only flag
                   and registers the read_only_authorizer callback.
        custom_path: Optional path for test databases.

    Yields:
        sqlite3.Connection with row_factory set to sqlite3.Row.
    """
    db_path = custom_path or get_resolved_db_path()

    if not db_path.exists():
        raise FileNotFoundError(
            f"Database file not found at: {db_path}\n"
            "The team's SQLite database has not yet been placed here. "
            "Use the Repository mock layer for testing until the schema is delivered."
        )

    # Layer 3: URI mode=ro
    if read_only:
        uri = f"file:{db_path.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        # Layer 2: Authorizer callback
        conn.set_authorizer(read_only_authorizer)
    else:
        conn = sqlite3.connect(str(db_path))

    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def execute_read_query(
    query: str,
    params: Tuple[Any, ...] = (),
    custom_path: Optional[Path] = None,
) -> List[dict]:
    """
    Execute a parameterized SELECT query with 3 layers of read-only protection.

    Guards:
      1. Pre-validation checks command prefix, statement chaining, and mutation keywords.
      2. Connection authorizer enforces SQLITE_OK on SELECT/READ only.
      3. SQLite URI mode=ro prevents filesystem modifications.
    """
    # Layer 1: Query Pre-validation
    validate_read_only_query(query)

    with get_db_connection(read_only=True, custom_path=custom_path) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
