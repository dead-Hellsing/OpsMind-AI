"""Shared SQLite location and writes for the application."""
from contextlib import contextmanager
import sqlite3
from pathlib import Path

from config import settings

ROOT = Path(__file__).resolve().parents[1]


def database_path():
    return (ROOT / settings.database_path).resolve()


@contextmanager
def get_connection():
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.executescript((ROOT / "database/schema.sql").read_text(encoding="utf-8"))


def verify_tables():
    with get_connection() as conn:
        return [row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name != 'sqlite_sequence' ORDER BY name"
        )]


if __name__ == "__main__":
    init_db()
    print(", ".join(verify_tables()))
