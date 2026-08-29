import json
import sqlite3
from typing import Any, Dict, Optional

DB_FILE = "tasks.db"


def _get_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_task_db():
    """Initialize the tasks table on startup."""
    with _get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                result TEXT
            )
        """
        )
        conn.commit()


# Ensure DB and table exist at module import
init_task_db()


def set_task(
    task_id: str, status: str, result: Optional[Dict[str, Any]] = None
):
    """Create or update a task status and result payload."""
    result_json = json.dumps(result) if result is not None else None
    with _get_connection() as conn:
        conn.execute(
            """
            INSERT INTO tasks (id, status, result)
            VALUES (?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                result = COALESCE(excluded.result, tasks.result)
        """,
            (task_id, status, result_json),
        )
        conn.commit()


def get_task(task_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve task state from SQLite database."""
    with _get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, status, result FROM tasks WHERE id = ?", (task_id,)
        )
        row = cursor.fetchone()

        if not row:
            return None

        result_payload = json.loads(row["result"]) if row["result"] else None
        return {
            "id": row["id"],
            "status": row["status"],
            "result": result_payload,
        }
