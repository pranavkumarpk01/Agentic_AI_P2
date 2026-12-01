"""Phase 8 – builds and compiles the support graph (guardrails, checkpointer, approval, memory)."""
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from app.config import DATA_DIR
from app.nodes import (approval_node, approval_outcome_node, input_guardrail_node,
                       load_memory_node, off_topic_node, order_node, policy_node, refund_node,
                       refusal_node, respond_node, router_node, save_memory_node)
from app.state import SupportState


def route_by_intent(state: SupportState) -> str:
    """Pick the next node from the router's intent; unknown intents fail to off_topic."""
    return {
        "order_status": "order_node",
        "policy": "policy_node",
        "refund": "refund_node",
    }.get(state.get("intent"), "off_topic_node")


def route_after_guardrail(state: SupportState) -> str:
    """Blocked messages skip everything and go straight to the refusal."""
    return "refusal_node" if state.get("block_reason") else "load_memory_node"


def route_after_refund(state: SupportState) -> str:
    """Large refunds go to manager approval; everything else is already answered."""
    return "approval_node" if state["result"].get("needs_approval") else "save_memory_node"


def build_graph():
    """Wire guardrail -> load_memory -> router -> one worker node -> save_memory -> respond."""
    g = StateGraph(SupportState)
    g.add_node("input_guardrail_node", input_guardrail_node)
    g.add_node("refusal_node", refusal_node)
    g.add_node("load_memory_node", load_memory_node)
    g.add_node("router_node", router_node)
    g.add_node("order_node", order_node)
    g.add_node("policy_node", policy_node)
    g.add_node("refund_node", refund_node)
    g.add_node("off_topic_node", off_topic_node)
    g.add_node("approval_node", approval_node)
    g.add_node("approval_outcome_node", approval_outcome_node)
    g.add_node("save_memory_node", save_memory_node)
    g.add_node("respond_node", respond_node)

    g.add_edge(START, "input_guardrail_node")
    g.add_conditional_edges("input_guardrail_node", route_after_guardrail,
                            ["refusal_node", "load_memory_node"])
    g.add_edge("refusal_node", END)
    g.add_edge("load_memory_node", "router_node")
    g.add_conditional_edges("router_node", route_by_intent,
                            ["order_node", "policy_node", "refund_node", "off_topic_node"])
    for node in ("order_node", "policy_node", "off_topic_node", "approval_outcome_node"):
        g.add_edge(node, "save_memory_node")
    g.add_conditional_edges("refund_node", route_after_refund, ["approval_node", "save_memory_node"])
    g.add_edge("approval_node", "approval_outcome_node")
    g.add_edge("save_memory_node", "respond_node")
    g.add_edge("respond_node", END)
    # WHY: checkpoints.db is its own file (separate from shop.db). check_same_thread=False
    # because LangGraph may use the connection from a different thread.
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATA_DIR / "checkpoints.db", check_same_thread=False)
    return g.compile(checkpointer=SqliteSaver(conn))


graph = build_graph()  # the CLI imports this
