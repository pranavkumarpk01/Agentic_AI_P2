"""Manager CLI: review PENDING refunds and resume the customer's paused graph.

Usage: python cli_manager.py
"""
from langgraph.types import Command

from app import tools
from app.graph import graph


def main() -> None:
    """List pending refunds, let the manager decide one, then resume its thread."""
    pending = tools.list_pending_refunds()
    if not pending:
        print("No pending refunds.")
        return

    print("Pending refunds:")
    for r in pending:
        print(f"  [{r['refund_id']}] order {r['order_id']} | customer {r['customer_id']} | "
              f"Rs {r['amount']:g} | thread {r['thread_id']}")

    chosen = next((r for r in pending if str(r["refund_id"]) == input("Refund ID to review: ").strip()), None)
    if chosen is None:
        print("Not a pending refund ID.")
        return

    print("\nRefund details:")
    for key in ("refund_id", "order_id", "item", "amount", "customer_id", "customer_name",
                "status", "thread_id", "created_at"):
        print(f"  {key}: {chosen[key]}")

    choice = input("\nDecision (approve/reject): ").strip().lower()
    if choice not in ("approve", "reject"):
        print("Decision must be 'approve' or 'reject'. Nothing changed.")
        return
    manager = input("Manager name: ").strip()
    note = input("Decision note: ").strip()
    if not manager:
        print("Manager name is required. Nothing changed.")
        return

    # Resume the exact customer thread; approval_node saves the decision to the DB.
    out = graph.invoke(
        Command(resume={"decision": choice, "manager": manager, "note": note}),
        config={"configurable": {"thread_id": chosen["thread_id"]}},
    )
    final = tools.get_refund(chosen["customer_id"], chosen["order_id"])
    print(f"\nRefund {final['refund_id']} is now {final['status']} "
          f"(decided by {final['decided_by']} at {final['decided_at']}).")
    print(f"Message for customer: {out['messages'][-1].content}")


if __name__ == "__main__":
    main()
