"""Phase 1 – shop database (data/shop.db): schema, seed data, connection helper.

Run `python -m app.db` to recreate the database from scratch and print orders.
"""
import sqlite3
from datetime import datetime, timedelta, timezone

from app.config import DATA_DIR

DB_PATH = DATA_DIR / "shop.db"

SCHEMA = """
CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    name        TEXT,
    email       TEXT
);

CREATE TABLE orders (
    order_id     TEXT PRIMARY KEY,
    customer_id  TEXT,
    item         TEXT,
    amount       REAL,
    status       TEXT CHECK (status IN ('PLACED', 'SHIPPED', 'DELIVERED')),
    delivered_at TEXT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

-- UNIQUE order_id: the database itself blocks a second refund for one order.
CREATE TABLE refunds (
    refund_id   INTEGER PRIMARY KEY,
    order_id    TEXT UNIQUE,
    customer_id TEXT,
    amount      REAL,
    status      TEXT CHECK (status IN ('APPROVED_AUTO', 'PENDING', 'APPROVED', 'REJECTED')),
    thread_id   TEXT,
    created_at  TEXT,
    decided_by  TEXT NULL,
    decided_at  TEXT NULL
);

CREATE TABLE audit_log (
    id       INTEGER PRIMARY KEY,
    ts       TEXT,
    actor    TEXT,
    action   TEXT,
    order_id TEXT,
    details  TEXT
);
"""

# (customer_id, name) – no emails given, so email stays NULL.
CUSTOMERS = [("C001", "Asha"), ("C002", "Ravi")]

# (order_id, customer_id, item, amount, status, days_since_delivery or None)
ORDERS = [
    ("101", "C001", "Phone cover", 450, "DELIVERED", 2),
    ("102", "C001", "Bluetooth speaker", 2500, "DELIVERED", 3),
    ("103", "C001", "Desk lamp", 799, "SHIPPED", None),
    ("104", "C001", "Backpack", 1299, "DELIVERED", 20),
    ("201", "C002", "Headphones", 1800, "DELIVERED", 1),
]


def get_connection() -> sqlite3.Connection:
    """Open shop.db with foreign keys enforced (SQLite has them off by default)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    # WHY WAL: the customer and manager use the app at the same time.
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def days_ago(days: int) -> str:
    """ISO 8601 UTC timestamp `days` before now, so the 7-day rule stays testable."""
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")


def init_db() -> None:
    """Delete any old shop.db, then create the tables and insert seed data."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # Start from scratch every time. WHY the -wal/-shm files too: in WAL mode a
    # leftover log from the old database could be applied to the new one.
    for suffix in ("", "-wal", "-shm"):
        DB_PATH.with_name(DB_PATH.name + suffix).unlink(missing_ok=True)

    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT INTO customers (customer_id, name) VALUES (?, ?)", CUSTOMERS
        )
        conn.executemany(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
            [
                (oid, cid, item, amt, status, days_ago(d) if d is not None else None)
                for oid, cid, item, amt, status, d in ORDERS
            ],
        )
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM orders").fetchall()
        for row in rows:
            print(row)
        print(f"{len(rows)} orders")
    finally:
        conn.close()
