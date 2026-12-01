"""Phase 3 – graph state shared by all nodes."""
from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class SupportState(TypedDict, total=False):
    """Minimal state. total=False because nodes fill fields in as the run goes."""

    messages: Annotated[list, add_messages]  # chat history; reducer appends, never overwrites
    customer_id: str   # set from the CLI argument only, never from chat text
    intent: str        # order_status | policy | refund | off_topic
    order_id: str | None  # order number the customer mentioned, if any
    block_reason: str | None  # set by input_guardrail_node when the message is blocked
    memories: list[str]  # this customer's saved preferences, loaded each turn
    route: str | None  # refund routing decision (auto | needs_approval | not_eligible), set by refund_node
    result: dict       # what the processing node found; respond_node words it
