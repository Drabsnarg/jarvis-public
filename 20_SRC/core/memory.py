import sqlite3
from datetime import datetime, timezone
from core.config import DB_PATH


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    _create_tables(conn)
    return conn


def _create_tables(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            type      TEXT NOT NULL,
            text      TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)
    conn.commit()


def log_event(type: str, text: str) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO events (type, text, timestamp) VALUES (?, ?, ?)",
            (type, text, datetime.now(timezone.utc).isoformat()),
        )
