"""Phase 11 – everything the web portals are allowed to do.

WHY: every function takes the logged-in user first and checks the role INSIDE,
so the permission holds no matter who calls it. customer_id and decided_by are
always taken from the verified user record, never from a form, URL or chat.
Refund rules stay in tools.py.
"""
import sqlite3
import threading
from collections import defaultdict

from langgraph.types import Command

from app import audit, auth, memory, tools
from app.db import get_connection
from app.graph import graph

REFUND_STATUSES = ["PENDING", "APPROVED_AUTO", "APPROVED", "REJECTED"]

# WHY: Streamlit serves users on separate threads. One lock per conversation
# stops two managers (or a double click) resuming the same refund at once.
_thread_locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)


def _config(thread_id: str) -> dict:
    """LangGraph picks the saved conversation by thread_id."""
    return {"configurable": {"thread_id": thread_id}}


def _query(sql: str, params: tuple = ()) -> list[dict]:
    """Run one read-only query on shop.db."""
    conn = get_connection()
    try:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def _is_paused(thread_id: str) -> bool:
    """True while the thread waits at interrupt() for a manager.

    WHY look for interrupts, not just a next node: a run that crashed halfway
    also has a next node, but nobody will resume it.
    """
    return any(task.interrupts for task in graph.get_state(_config(thread_id)).tasks)


# --- Customer actions -----------------------------------------------------

def get_chat(user: dict, thread_id: str) -> tuple[list[tuple[str, str]], bool]:
    """Return ([(role, text), ...], awaiting_approval) for the customer's own thread."""
    auth.require_thread_owner(user, thread_id)  # RBAC: customer role + ownership, before loading
    messages = graph.get_state(_config(thread_id)).values.get("messages", [])
    history = [("user" if m.type == "human" else "assistant", m.text) for m in messages]
    return history, _is_paused(thread_id)


def send_message(user: dict, thread_id: str, text: str) -> None:
    """Run one chat turn (this is also the only way to request a refund)."""
    me = auth.require_thread_owner(user, thread_id)  # RBAC: customer role + own thread only
    with _thread_locks[thread_id]:
        # New input on a paused thread would abandon the pending approval.
        if _is_paused(thread_id):
            return
        # RBAC: customer_id comes from the user record, never from the chat text.
        graph.invoke({"messages": [("user", text)], "customer_id": me["customer_id"]},
                     _config(thread_id))


def my_orders(user: dict) -> list[dict]:
    """The logged-in customer's orders."""
    me = auth.require_role(user, "customer")  # RBAC: scoped to the record's customer_id
    return tools.list_my_orders(me["customer_id"])


def my_refunds(user: dict) -> list[dict]:
    """The logged-in customer's refunds and their outcomes."""
    me = auth.require_role(user, "customer")  # RBAC: the WHERE clause limits to own rows
    return _query(
        "SELECT order_id, amount, status, decided_by, decided_at FROM refunds "
        "WHERE customer_id = ? ORDER BY refund_id DESC",
        (me["customer_id"],),
    )


def my_preferences(user: dict) -> list[dict]:
    """The logged-in customer's saved preferences."""
    me = auth.require_role(user, "customer")  # RBAC: preferences are private, even from managers
    return memory.list_memories(me["customer_id"])


def delete_preference(user: dict, memory_id: int) -> bool:
    """Delete one of the customer's own preferences. False if it is not theirs."""
    me = auth.require_role(user, "customer")  # RBAC: delete is scoped by customer_id too
    return memory.delete_memory(me["customer_id"], memory_id)


# --- Manager actions ------------------------------------------------------

def pending_refunds(user: dict) -> list[dict]:
    """Every PENDING refund, with the customer's login email."""
    auth.require_role(user, "manager")  # RBAC: shows other people's data
    emails = auth.customer_emails()
    return [{**r, "customer_email": emails.get(r["customer_id"], "-")}
            for r in tools.list_pending_refunds()]


def all_refunds(user: dict, status: str | None = None) -> list[dict]:
    """Every refund, optionally filtered by status."""
    auth.require_role(user, "manager")  # RBAC: shows every customer's refunds
    sql = "SELECT * FROM refunds"
    if status:
        return _query(sql + " WHERE status = ? ORDER BY refund_id DESC", (status,))
    return _query(sql + " ORDER BY refund_id DESC")


def all_orders(user: dict) -> list[dict]:
    """Every order. Read-only: there is no function that lets a manager edit one."""
    auth.require_role(user, "manager")  # RBAC: shows every customer's orders
    return _query("SELECT * FROM orders ORDER BY customer_id, order_id")


def audit_rows(user: dict, limit: int = 100) -> list[dict]:
    """The latest audit rows, newest first."""
    auth.require_role(user, "manager")  # RBAC: the log names every user
    return audit.latest(limit)


def decide_refund(user: dict, refund_id: int, decision: str, note: str = "") -> str:
    """Approve or reject a PENDING refund by resuming the customer's thread.

    Returns a message for the manager; raises ValueError if refused.
    """
    # RBAC: only managers decide. decided_by is this verified email, never typed.
    me = auth.require_role(user, "manager")
    if decision not in ("approve", "reject"):
        raise ValueError("Decision must be 'approve' or 'reject'.")

    refund = _find_pending(refund_id)
    thread_id = refund["thread_id"]  # from the database, not from the screen
    with _thread_locks[thread_id]:
        refund = _find_pending(refund_id)  # re-check: someone may have just decided it
        paused_on = graph.get_state(_config(thread_id)).values.get("order_id")
        if not _is_paused(thread_id) or paused_on != refund["order_id"]:
            raise ValueError("The customer's conversation is not waiting on this refund.")
        try:
            # Same resume call as cli_manager.py; approval_node saves the decision.
            graph.invoke(
                Command(resume={"decision": decision, "manager": me["email"], "note": note.strip()}),
                _config(thread_id),
            )
        except Exception:
            # Later nodes call the LLM, so the run can fail AFTER the decision is saved.
            status = tools.get_refund(refund["customer_id"], refund["order_id"])["status"]
            if status == "PENDING":
                raise
            return (f"Refund {refund_id} is saved as {status}, but the reply to the customer "
                    "could not be generated. They can see the status under 'My refunds'.")

    status = tools.get_refund(refund["customer_id"], refund["order_id"])["status"]
    return f"Refund {refund_id} for order {refund['order_id']} is now {status}."


def _find_pending(refund_id: int) -> dict:
    """Return the PENDING refund with this id, or raise ValueError."""
    for refund in tools.list_pending_refunds():
        if refund["refund_id"] == refund_id:
            return refund
    raise ValueError("This refund is no longer pending.")
