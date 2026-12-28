"""Settings of the optional services the user connects to Atlas."""

import json
from contextlib import closing

from backend.memory import store


class IntegrationError(ValueError):
    """A failure of a connected service whose message can be shown to the user."""


def _connection():
    conn = store._get_connection()
    conn.execute("CREATE TABLE IF NOT EXISTS integrations (name TEXT PRIMARY KEY, document TEXT NOT NULL)")
    return closing(conn)


def load(name: str) -> dict | None:
    with _connection() as conn:
        row = conn.execute("SELECT document FROM integrations WHERE name = ?", (name,)).fetchone()
    return json.loads(row[0]) if row else None


def save(name: str, document: dict) -> None:
    with _connection() as conn, conn:
        conn.execute(
            "INSERT OR REPLACE INTO integrations (name, document) VALUES (?, ?)", (name, json.dumps(document)),
        )


def forget(name: str) -> None:
    with _connection() as conn, conn:
        conn.execute("DELETE FROM integrations WHERE name = ?", (name,))
