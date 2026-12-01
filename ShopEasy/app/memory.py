"""Phase 7 – long-term customer memory (data/memory.db, separate from the other DBs).

Memories are short facts about how a customer wants to be served. They are
always read and written by customer_id, which comes from the CLI session.
"""
import sqlite3
from datetime import datetime, timezone

from app.config import DATA_DIR

MEMORY_DB_PATH = DATA_DIR / "memory.db"


def _connect() -> sqlite3.Connection:
    """Open memory.db, creating the folder and table on first use."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(MEMORY_DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")  # several web users read and write at once
    conn.execute(
        "CREATE TABLE IF NOT EXISTS memories ("
        "id INTEGER PRIMARY KEY, customer_id TEXT, fact TEXT, created_at TEXT)"
    )
    return conn


def load_memories(customer_id: str) -> list[str]:
    """Return this customer's saved facts, oldest first (never anyone else's)."""
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT fact FROM memories WHERE customer_id = ? ORDER BY id", (customer_id,)
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def save_memory(customer_id: str, fact: str) -> bool:
    """Save a fact unless this customer already has it. Returns True if saved.

    WHY: duplicates are compared ignoring case and surrounding spaces, so
    "Prefers short replies." and "prefers short replies. " count as the same.
    """
    fact = fact.strip()
    if not fact:
        return False
    conn = _connect()
    try:
        existing = {f.casefold() for f in load_memories(customer_id)}
        if fact.casefold() in existing:
            return False
        with conn:
            conn.execute(
                "INSERT INTO memories (customer_id, fact, created_at) VALUES (?, ?, ?)",
                (customer_id, fact, datetime.now(timezone.utc).isoformat(timespec="seconds")),
            )
        return True
    finally:
        conn.close()


def list_memories(customer_id: str) -> list[dict]:
    """This customer's facts with their ids, so the portal can offer delete."""
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT id, fact, created_at FROM memories WHERE customer_id = ? ORDER BY id",
            (customer_id,),
        ).fetchall()
        return [{"id": r[0], "fact": r[1], "created_at": r[2]} for r in rows]
    finally:
        conn.close()


def delete_memory(customer_id: str, memory_id: int) -> bool:
    """Delete one fact, only if it belongs to customer_id. Returns True if deleted.

    WHY customer_id in the WHERE clause: memory ids are small numbers anyone
    could guess, so the id alone must never be enough.
    """
    conn = _connect()
    try:
        with conn:
            cur = conn.execute(
                "DELETE FROM memories WHERE id = ? AND customer_id = ?", (memory_id, customer_id)
            )
        return cur.rowcount == 1
    finally:
        conn.close()
