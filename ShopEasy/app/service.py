"""Phase 10 – the few graph actions a user interface needs.

WHY: app.py should only draw the screen. Anything that decides what happens to
a conversation or a refund lives here, next to the graph.
"""
from langgraph.types import Command

from app import tools
from app.graph import graph

AWAITING_TEXT = ("Your refund request has been sent to our manager for approval. "
                 "You will receive an update here once it is decided.")


def _config(thread_id: str) -> dict:
    """LangGraph picks the saved conversation by thread_id."""
    return {"configurable": {"thread_id": thread_id}}


def is_awaiting_approval(thread_id: str) -> bool:
    """True while the thread is paused at interrupt(), waiting for a manager.

    WHY look for interrupts, not just a 'next' node: a run that crashed halfway
    (e.g. the LLM was unavailable) also has a next node, but no manager is
    going to resume it, so the customer must not be locked out of the chat.
    """
    return any(task.interrupts for task in graph.get_state(_config(thread_id)).tasks)


def chat_history(thread_id: str) -> list[tuple[str, str]]:
    """The saved conversation as (role, text) pairs, role = 'user' or 'assistant'.

    WHY read from the checkpoint: when a manager resumes the thread, the outcome
    message is saved there, so the customer sees it without any extra copying.
    """
    messages = graph.get_state(_config(thread_id)).values.get("messages", [])
    return [("user" if m.type == "human" else "assistant", m.text) for m in messages]


def send_message(customer_id: str, thread_id: str, text: str) -> None:
    """Run one customer turn. customer_id comes from the session, never from text.

    WHY the early return: new input on a paused thread would abandon the pending
    approval, so nothing is sent until the manager has decided.
    """
    if is_awaiting_approval(thread_id):
        return
    graph.invoke({"messages": [("user", text)], "customer_id": customer_id}, _config(thread_id))


def decide_pending_refund(refund_id: int, decision: str, manager: str, note: str = "") -> str:
    """Resume the paused thread behind a PENDING refund; return a summary for the manager.

    Raises ValueError if refused. WHY all the checks come first: the thread to
    resume is read from the database (not from the screen), and a stale button
    or a thread that is not paused on this order must change nothing.
    """
    manager = manager.strip()
    if decision not in ("approve", "reject") or not manager:
        raise ValueError("A manager name is required to approve or reject.")

    refund = next((r for r in tools.list_pending_refunds() if r["refund_id"] == refund_id), None)
    if refund is None:
        raise ValueError("This refund is no longer pending.")

    config = _config(refund["thread_id"])
    paused_on = graph.get_state(config).values.get("order_id")
    if not is_awaiting_approval(refund["thread_id"]) or paused_on != refund["order_id"]:
        raise ValueError("The customer's conversation is not waiting on this refund.")

    # approval_node receives this value from interrupt() and saves the decision.
    graph.invoke(Command(resume={"decision": decision, "manager": manager, "note": note.strip()}),
                 config)

    final = tools.get_refund(refund["customer_id"], refund["order_id"])
    return f"Refund {refund_id} for order {refund['order_id']} is now {final['status']}."
