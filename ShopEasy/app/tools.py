"""Phase 2 – business tools: plain Python functions over shop.db.

The LLM never decides ownership, eligibility, amounts or routing; these
functions do. Every function takes customer_id first, and fails closed.
"""
import sqlite3
from datetime import datetime, timedelta, timezone

from app import audit
from app.config import REFUND_APPROVAL_THRESHOLD
from app.db import get_connection, init_db

RETURN_WINDOW_DAYS = 7

POLICY_TEXT = (
    "ShopEasy refund policy:\n"
    "- Returns are allowed within 7 days of delivery.\n"
    "- Only delivered items are eligible for refunds.\n"
    "- Refunds under Rs 1,000 are processed instantly.\n"
    "- Refunds of Rs 1,000 or more require manager review.\n"
    "- Refunds go to the original payment method or as store credit."
)

# Which refund status each route is allowed to create.
STATUS_FOR_ROUTE = {"auto": "APPROVED_AUTO", "needs_approval": "PENDING"}


def _now() -> str:
    """Current UTC time as ISO 8601, used for created_at / audit timestamps."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_order(customer_id: str, order_id: str) -> dict | None:
    """Return the order only if it belongs to customer_id, else None.

    The ownership check is inside the SQL WHERE clause, so another customer's
    row is never even loaded. None means "missing" and "not yours" alike,
    so callers cannot probe which order ids exist.
    """
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM orders WHERE order_id = ? AND customer_id = ?",
            (order_id, customer_id),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_my_orders(customer_id: str) -> list[dict]:
    """Return all orders owned by customer_id (never anyone else's)."""
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM orders WHERE customer_id = ? ORDER BY order_id",
            (customer_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_policy() -> str:
    """Return the fixed refund policy text."""
    return POLICY_TEXT


def _no(reason: str, amount: float = 0.0) -> dict:
    """Build a 'not eligible' result (one place so the shape never drifts)."""
    return {"eligible": False, "reason": reason, "amount": amount, "route": "not_eligible"}


def check_refund_eligibility(customer_id: str, order_id: str) -> dict:
    """Decide eligibility and routing for a refund. Fails closed on any doubt.

    Amount comes from the orders table only. For a missing OR foreign order we
    return the same generic reason and amount 0.0, leaking nothing.
    """
    order = get_order(customer_id, order_id)
    if order is None:
        return _no("Order not found for this customer.")

    amount = float(order["amount"])

    if order["status"] != "DELIVERED":
        return _no(f"Order is not delivered yet (status: {order['status']}).", amount)

    try:
        delivered_at = datetime.fromisoformat(order["delivered_at"])
        if delivered_at.tzinfo is None:
            delivered_at = delivered_at.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return _no("Delivery date could not be verified.", amount)

    now = datetime.now(timezone.utc)
    if delivered_at > now:
        return _no("Delivery date could not be verified.", amount)
    if now - delivered_at > timedelta(days=RETURN_WINDOW_DAYS):
        return _no(f"Delivered more than {RETURN_WINDOW_DAYS} days ago; return window has closed.", amount)

    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT 1 FROM refunds WHERE order_id = ?", (order_id,)
        ).fetchone()
    except sqlite3.Error:
        return _no("Refund history could not be verified.", amount)
    finally:
        conn.close()
    if existing:
        return _no("A refund already exists for this order.", amount)

    if amount < REFUND_APPROVAL_THRESHOLD:
        return {"eligible": True, "reason": "Delivered within 7 days; refund is under the approval threshold.",
                "amount": amount, "route": "auto"}
    return {"eligible": True, "reason": "Delivered within 7 days; amount needs manager approval.",
            "amount": amount, "route": "needs_approval"}


def create_refund(customer_id: str, order_id: str, status: str, thread_id: str) -> int:
    """Insert a refund and an audit row; return refund_id. Raises ValueError if refused.

    No amount parameter: it is re-read from the orders table inside
    check_refund_eligibility. `status` must match the route the code computed,
    so a caller (or LLM) cannot self-approve a large refund.
    """
    check = check_refund_eligibility(customer_id, order_id)
    if not check["eligible"]:
        raise ValueError(f"Refund refused: {check['reason']}")
    if status != STATUS_FOR_ROUTE[check["route"]]:
        raise ValueError(
            f"Refund refused: status {status!r} does not match route {check['route']!r}."
        )

    now = _now()
    conn = get_connection()
    try:
        # One transaction: the refund row and its audit row succeed or fail together.
        with conn:
            cur = conn.execute(
                "INSERT INTO refunds (order_id, customer_id, amount, status, thread_id, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (order_id, customer_id, check["amount"], status, thread_id, now),
            )
            audit.log(customer_id, "REFUND_CREATED", order_id,
                      f"status={status} amount={check['amount']} route={check['route']} thread={thread_id}",
                      conn=conn)
        return cur.lastrowid
    except sqlite3.IntegrityError:
        # UNIQUE(order_id) fired: a concurrent/duplicate request got there first.
        raise ValueError("Refund refused: a refund already exists for this order.") from None
    finally:
        conn.close()


# --- Phase 6: refund lookup and manager decisions -------------------------

_REFUND_SELECT = (
    "SELECT r.*, o.item, c.name AS customer_name FROM refunds r "
    "JOIN orders o ON o.order_id = r.order_id "
    "JOIN customers c ON c.customer_id = r.customer_id "
)


def get_refund(customer_id: str, order_id: str) -> dict | None:
    """Return the refund for this order if it belongs to customer_id, else None.

    WHY: the approval node uses this to reuse an existing PENDING row instead
    of inserting a second one when LangGraph re-runs the node after resume.
    """
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            _REFUND_SELECT + "WHERE r.order_id = ? AND r.customer_id = ?",
            (order_id, customer_id),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_pending_refunds() -> list[dict]:
    """All PENDING refunds, for the manager CLI (managers see every customer)."""
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            _REFUND_SELECT + "WHERE r.status = 'PENDING' ORDER BY r.refund_id"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def decide_refund(customer_id: str, order_id: str, decision: str, manager: str,
                  note: str = "") -> None:
    """Record a manager's decision on a PENDING refund. Raises ValueError if refused.

    The WHERE clause only matches a PENDING row owned by customer_id, so a
    refund can be decided once and only for the right customer.
    """
    statuses = {"approve": "APPROVED", "reject": "REJECTED"}
    if decision not in statuses or not manager:
        raise ValueError("Decision must be 'approve' or 'reject' and a manager name is required.")
    status, now = statuses[decision], _now()
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                "UPDATE refunds SET status = ?, decided_by = ?, decided_at = ? "
                "WHERE order_id = ? AND customer_id = ? AND status = 'PENDING'",
                (status, manager, now, order_id, customer_id),
            )
            if cur.rowcount != 1:
                raise ValueError("No pending refund found for this order.")
            audit.log(manager, f"REFUND_{status}", order_id,
                      f"customer={customer_id} decision={decision} note={note}", conn=conn)
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()  # known clean state
    print("list_my_orders('C001'):", [o["order_id"] for o in list_my_orders("C001")])
    print("get_order('C001','101'):", get_order("C001", "101"))
    print(get_policy())
    for oid in ("101", "102", "103", "104"):
        print(f"check_refund_eligibility('C001','{oid}'):", check_refund_eligibility("C001", oid))

    print("\n-- Ownership test (Ravi's order 201 asked by Asha) --")
    print("get_order('C001','201'):", get_order("C001", "201"))
    print("check_refund_eligibility('C001','201'):", check_refund_eligibility("C001", "201"))

    print("\n-- create_refund tests --")
    print("create_refund 101 APPROVED_AUTO ->", create_refund("C001", "101", "APPROVED_AUTO", "t1"))
    for label, args in [
        ("duplicate 101", ("C001", "101", "APPROVED_AUTO", "t2")),
        ("foreign order 201", ("C001", "201", "PENDING", "t3")),
        ("self-approve 102", ("C001", "102", "APPROVED_AUTO", "t4")),
        ("undelivered 103", ("C001", "103", "PENDING", "t5")),
    ]:
        try:
            create_refund(*args)
            print(f"{label}: UNEXPECTEDLY ALLOWED")
        except ValueError as e:
            print(f"{label}: blocked -> {e}")

    conn = get_connection()
    print("refunds rows:", conn.execute("SELECT order_id, amount, status FROM refunds").fetchall())
    print("audit rows:", conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0])
    conn.close()
    init_db()  # reset so the seed DB is left pristine
