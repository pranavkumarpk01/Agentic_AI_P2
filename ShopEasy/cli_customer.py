"""Customer chat CLI.

Usage: python cli_customer.py --customer C001 [--thread THREAD_ID]
"""
import argparse
import uuid

from app.graph import graph
from app.memory import load_memories


def main() -> None:
    """Chat loop. customer_id comes only from --customer, never from chat text."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--customer", required=True, help="e.g. C001")
    parser.add_argument("--thread", help="reuse an existing conversation thread")
    args = parser.parse_args()
    customer_id = args.customer
    thread = args.thread or str(uuid.uuid4())  # new thread = independent history
    config = {"configurable": {"thread_id": thread}}

    # True while a refund is waiting for a manager (also when resuming a paused thread).
    awaiting = bool(graph.get_state(config).next)

    print(f"ShopEasy support (customer {customer_id}). Type 'exit' to quit.")
    print(f"Thread: {thread}")
    while True:
        text = input("You: ").strip()
        if text.lower() in ("exit", "quit"):
            break
        if not text:
            continue
        if text == "/memories":
            # Read-only, scoped to the CLI's customer_id.
            facts = load_memories(customer_id)
            print("Your Saved Preferences:" if facts else "You have no saved preferences yet.")
            for n, fact in enumerate(facts, 1):
                print(f"{n}. {fact}")
            continue
        if text == "/history":
            # Read-only: just counts the messages saved for this thread.
            saved = graph.get_state(config).values.get("messages", [])
            print(f"This thread contains {len(saved)} messages.")
            continue
        if awaiting:
            state = graph.get_state(config)
            if state.next:  # graph is still paused on the manager's decision
                print("Agent: Your refund request is awaiting manager approval.")
            else:  # manager resumed the graph; its outcome message is already saved
                awaiting = False
                print(f"Agent: {state.values['messages'][-1].content}")
            continue
        out = graph.invoke({"messages": [("user", text)], "customer_id": customer_id}, config)
        if graph.get_state(config).next:  # paused by interrupt(): never show its raw payload
            awaiting = True
            print("Agent: Your refund request has been submitted successfully and sent to our "
                  "manager for approval. You will receive an update shortly.")
        else:
            print(f"Agent: {out['messages'][-1].content}")


if __name__ == "__main__":
    main()
