"""Phase 3 – graph nodes. Each node takes the state and returns a partial update.

The LLM interprets (router, respond); plain Python decides (tools).
"""
from typing import Literal

from langchain_core.messages import AIMessage, RemoveMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from app import audit, memory, tools
from app.guardrails import check_input, clean_output
from app.llm import get_llm
from app.state import SupportState


REFUSAL_TEXT = ("Sorry, I can't help with that request. I can help with your ShopEasy orders, "
                "our return policy, and refunds.")


def input_guardrail_node(state: SupportState) -> dict:
    """First node: validate the latest message before any business logic sees it.

    WHY: blocked text must never reach the router, tools or memory. The reason
    goes into state (and the audit log), never back to the customer, so
    attackers learn nothing about which rule fired.
    """
    text = state["messages"][-1].text
    ok, reason = check_input(text)
    if ok:
        return {"block_reason": None}  # reset: state persists between turns
    audit.log(state["customer_id"], "INPUT_BLOCKED", None, f"{reason} | input: {clean_output(text)[:200]}")
    return {"block_reason": reason}


def refusal_node(state: SupportState) -> dict:
    """Polite refusal for blocked input; also removes the blocked message from history.

    WHY: the router and LLMs read the saved conversation, so a blocked
    injection must not stay in it to influence later turns.
    """
    blocked = state["messages"][-1]
    return {"messages": [RemoveMessage(id=blocked.id), AIMessage(content=clean_output(REFUSAL_TEXT))]}


class RouteDecision(BaseModel):
    """Schema the LLM must fill in when classifying a message."""

    intent: Literal["order_status", "policy", "refund", "off_topic"] = Field(
        description="order_status: asking about an order; policy: asking about return/refund "
        "rules; refund: wants a refund or return; off_topic: anything else."
    )
    order_id: str | None = Field(
        default=None, description="Order number mentioned in the message, digits only, else null."
    )


def router_node(state: SupportState) -> dict:
    """Classify the latest message into an intent and pull out an order id.

    The whole saved conversation is sent so follow-ups like "what was its
    status?" can be resolved to the order mentioned earlier.

    Structured output makes the LLM return a validated object, not free text,
    so the graph can route on it safely. customer_id is never touched here.
    """
    llm = get_llm().with_structured_output(RouteDecision)
    decision = llm.invoke(
        [SystemMessage(content="Classify the customer's LATEST message for an online store's support "
                               "bot. If it refers to an order from earlier in the conversation "
                               "(e.g. 'it', 'that order'), return that order's number.")]
        + state["messages"]
    )
    return {"intent": decision.intent, "order_id": decision.order_id}


def order_node(state: SupportState) -> dict:
    """Look up the order via get_order, scoped to the session's customer_id.

    WHY: ownership is enforced inside the tool; a foreign or unknown order
    gives the same 'not found' result, so nothing about it can leak.
    """
    order_id = state.get("order_id")
    if not order_id:
        return {"result": {"found": False, "note": "No order number was given; ask the customer for it."}}
    order = tools.get_order(state["customer_id"], order_id)
    if order is None:
        return {"result": {"found": False, "order_id": order_id, "note": "Order not found for this customer."}}
    return {"result": {"found": True, "order": order}}


def policy_node(state: SupportState) -> dict:
    """Fetch the fixed policy text; respond_node must answer only from it."""
    return {"result": {"policy": tools.get_policy()}}


def off_topic_node(state: SupportState) -> dict:
    """Politely refuse; we never try to answer unrelated questions."""
    return {"result": {"final": "Sorry, I can only help with ShopEasy orders, our return policy, "
                                "and refunds. Is there anything like that I can help you with?"}}


def refund_node(state: SupportState, config: RunnableConfig) -> dict:
    """Check eligibility in code, then either answer directly or ask for approval.

    WHY: the LLM never decides refunds. Under the threshold the refund is
    created here; at or above it we set needs_approval and the graph goes to
    approval_node. The amount always comes from the orders table.
    """
    customer_id, order_id = state["customer_id"], state.get("order_id")
    if not order_id:
        return {"result": {"final": "Which order would you like a refund for? Please share the order number."}}

    check = tools.check_refund_eligibility(customer_id, order_id)
    route = check["route"]  # also saved in state so the evaluation can read it
    if not check["eligible"]:
        return {"route": route,
                "result": {"final": f"Sorry, I can't process a refund for order {order_id}. {check['reason']}"}}
    if route == "needs_approval":
        return {"route": route, "result": {"needs_approval": True}}

    try:
        thread_id = config["configurable"]["thread_id"]
        tools.create_refund(customer_id, order_id, "APPROVED_AUTO", thread_id)
    except ValueError as err:
        return {"result": {"final": f"Sorry, I can't process that refund. {err}"}}
    return {"route": route,
            "result": {"final": f"Your refund of Rs {check['amount']:g} for order {order_id} "
                                "has been approved and will be processed instantly."}}


def approval_node(state: SupportState, config: RunnableConfig) -> dict:
    """Create a PENDING refund (once), pause for a manager, then record the decision.

    WHY: interrupt() makes LangGraph re-run this node from the top on resume.
    So the row is looked up first and only inserted if missing; the DB's
    UNIQUE(order_id) is the backstop. All DB writes happen outside the
    LLM's control; the manager's decision arrives as the resume value.
    """
    customer_id, order_id = state["customer_id"], state["order_id"]
    thread_id = config["configurable"]["thread_id"]

    refund = tools.get_refund(customer_id, order_id)  # ownership-scoped
    if refund is None:
        check = tools.check_refund_eligibility(customer_id, order_id)
        if check["route"] != "needs_approval":
            return {"result": {"final": f"Sorry, I can't process a refund for order {order_id}. {check['reason']}"}}
        try:
            tools.create_refund(customer_id, order_id, "PENDING", thread_id)
        except ValueError as err:
            return {"result": {"final": f"Sorry, I can't process that refund. {err}"}}
        refund = tools.get_refund(customer_id, order_id)
    elif refund["thread_id"] != thread_id:
        return {"result": {"final": f"A refund request already exists for order {order_id}."}}

    note = ""
    if refund["status"] == "PENDING":
        decision = interrupt({
            "refund_id": refund["refund_id"],
            "order_id": order_id,
            "item": refund["item"],
            "amount": refund["amount"],
            "customer_id": customer_id,
            "customer_name": refund["customer_name"],
        })
        note = decision.get("note", "")
        tools.decide_refund(customer_id, order_id, decision["decision"], decision["manager"], note)
    return {"result": {"refund_decided": True, "order_id": order_id, "note": note}}


def approval_outcome_node(state: SupportState) -> dict:
    """Build the customer message from the refund's real status in the database."""
    result = state["result"]
    refund = tools.get_refund(state["customer_id"], result["order_id"])
    status = refund["status"] if refund else None
    note = f" Manager's note: {result['note']}" if result.get("note") else ""
    if status == "APPROVED":
        text = (f"Good news! Your refund of Rs {refund['amount']:g} for order "
                f"{result['order_id']} has been approved.{note}")
    elif status == "REJECTED":
        text = (f"We're sorry, but your refund request for order {result['order_id']} "
                f"was not approved.{note}")
    else:
        text = "Your refund request is still awaiting manager approval."
    return {"result": {"final": text}}


class MemoryExtraction(BaseModel):
    """Schema for preferences found in a customer message (empty list = nothing)."""

    facts: list[str] = Field(
        default_factory=list,
        description="Lasting service preferences the customer EXPLICITLY stated, each a short "
        "third-person sentence like 'Prefers short replies.' Empty list if none.",
    )


MAX_FACTS_PER_MESSAGE = 3
MAX_FACT_LENGTH = 100


def load_memory_node(state: SupportState) -> dict:
    """Load saved preferences at the start of every turn.

    WHY: uses only state['customer_id'] (set by the CLI), so one customer can
    never load another's memories.
    """
    return {"memories": memory.load_memories(state["customer_id"])}


def _is_safe_fact(fact: str) -> bool:
    """Code-side guard: the LLM interprets, but code blocks order ids, phone numbers, emails."""
    return bool(fact.strip()) and len(fact) <= MAX_FACT_LENGTH and not any(
        ch.isdigit() or ch == "@" for ch in fact
    )


def save_memory_node(state: SupportState) -> dict:
    """Save lasting service preferences the customer explicitly stated in the latest message.

    WHY: runs before respond_node so a preference given in this very message
    already shapes the reply. Saving is skipped for anything unsafe or duplicate.
    """
    customer_id = state["customer_id"]
    existing = memory.load_memories(customer_id)
    llm = get_llm().with_structured_output(MemoryExtraction)
    found = llm.invoke([
        SystemMessage(content=(
            "Extract lasting SERVICE PREFERENCES the customer explicitly states in their latest "
            "message, such as reply style, preferred refund method (e.g. store credit), or how to "
            "contact them. Do NOT extract order details or order numbers, one-off requests, "
            "questions, personal or sensitive information, or anything you would have to infer. "
            "Write each as a short third-person sentence, e.g. 'Prefers short replies.', "
            "'Prefers store credit for refunds.', 'Prefers email communication.' Return an empty "
            "list if there is none. Already saved (do not repeat): " + (str(existing) or "none")
        )),
        state["messages"][-1],
    ])
    for fact in found.facts[:MAX_FACTS_PER_MESSAGE]:
        if _is_safe_fact(fact):
            memory.save_memory(customer_id, fact)
    return {"memories": memory.load_memories(customer_id)}  # reply can use new ones right away


def respond_node(state: SupportState) -> dict:
    """Write the customer-facing reply from state['result'], following saved preferences.

    With no saved preferences, fixed replies ('final') pass through unchanged.
    With preferences, the LLM may only adjust style and mention the preferred
    refund method: facts, decisions and policy come from the result untouched.
    """
    result, memories = state["result"], state.get("memories", [])
    if "final" in result and not memories:
        text = result["final"]
    else:
        data = result["final"] if "final" in result else result
        prefs = "\n".join(f"- {m}" for m in memories) or "none"
        system = SystemMessage(content=(
            "You are ShopEasy's support assistant. Write the reply using ONLY the DATA below; do "
            "not add facts, promises or policy, and never change any decision, amount or status.\n"
            "Follow the customer's saved preferences for style (e.g. keep it short). If the reply "
            "concerns a refund and they saved a preferred refund method, mention that method as "
            "their stated preference; do not promise it, since policy says refunds go to the "
            "original payment method or as store credit.\n"
            f"Saved preferences:\n{prefs}\n\nDATA: {data}"
        ))
        # .text joins content blocks into one string (some Gemini models return a block list)
        text = get_llm().invoke([system] + state["messages"][-1:]).text
    return {"messages": [AIMessage(content=clean_output(text))]}  # mask emails/phones last
