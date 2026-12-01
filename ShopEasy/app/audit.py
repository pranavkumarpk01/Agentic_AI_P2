"""Phase 8 – audit logging into the existing audit_log table (data/shop.db)."""
import sqlite3
from datetime import datetime, timezone

from app.db import get_connection


def latest(limit: int = 20) -> list[dict]:
    """Return the newest audit rows first, for the manager view.

    WHY order by id, not ts: timestamps only have second precision.
    """
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def log(actor: str, action: str, order_id: str | None, details: str,
        conn: sqlite3.Connection | None = None) -> None:
    """Insert one audit row; the timestamp is generated here.

    WHY the optional conn: refund writes pass their own connection so the
    audit row and the business change commit (or roll back) together. With no
    conn we open one and commit. A missing order_id is stored as NULL.
    """
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sql = "INSERT INTO audit_log (ts, actor, action, order_id, details) VALUES (?, ?, ?, ?, ?)"
    row = (ts, actor, action, order_id, details)
    if conn is not None:
        conn.execute(sql, row)  # caller commits
        return
    own = get_connection()
    try:
        with own:
            own.execute(sql, row)
    finally:
        own.close()
