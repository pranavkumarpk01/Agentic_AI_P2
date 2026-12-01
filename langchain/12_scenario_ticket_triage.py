"""
12_scenario_ticket_triage.py  -  SCENARIO 1: e-commerce ticket triage.

Blocks used (numbers are the topics):
  prompt templates (3) + structured output (4) + routing (7)
  + batch (6) + retry and fallback (8)

RUN:  python 12_scenario_ticket_triage.py
NOTE: needs a real model (structured output).
"""
from typing import Literal

from pydantic import BaseModel, Field
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnablePassthrough

from llm import get_model
from util import banner

model = get_model()
parser = StrOutputParser()


# --- (4) structured output: category + urgency --------------------------------
class TicketInfo(BaseModel):
    category: Literal["refund", "delivery", "other"] = Field(description="Type of the ticket")
    urgency: Literal["low", "medium", "high"] = Field(description="How urgent it is for the customer")


classify = (
    ChatPromptTemplate.from_template(           # (3) prompt template
        "Classify this e-commerce support ticket.\n\nTicket: {ticket}")
    | model.with_structured_output(TicketInfo)
)

# --- one reply chain per path --------------------------------------------------
refund_chain = ChatPromptTemplate.from_template(
    "You are a refund specialist. Urgency: {urgency}. Write a short, kind reply that explains "
    "refunds take 5 to 7 working days.\n\nTicket: {ticket}") | model | parser
delivery_chain = ChatPromptTemplate.from_template(
    "You are a delivery specialist. Urgency: {urgency}. Write a short reply that apologises and "
    "says we are tracing the parcel.\n\nTicket: {ticket}") | model | parser
human_chain = RunnableLambda(lambda d: f"[Sent to a human agent, urgency {d['urgency']}] {d['ticket']}")


# --- (7) routing: pick the chain by category ------------------------------------
def flatten(data: dict) -> dict:
    info: TicketInfo = data["info"]
    return {"ticket": data["ticket"], "category": info.category, "urgency": info.urgency}


def route(data: dict):
    print(f"  routed as {data['category']:9} urgency={data['urgency']:6} <- {data['ticket'][:45]}")
    return {"refund": refund_chain, "delivery": delivery_chain}.get(data["category"], human_chain)


triage = (
    RunnablePassthrough.assign(info=classify)    # keeps "ticket", adds "info"
    | RunnableLambda(flatten)
    | RunnableLambda(route)
)

# --- (8) reliability for the busy sale day -------------------------------------
triage = triage.with_retry(stop_after_attempt=3)

# --- (6) batch: clear the overnight backlog in one run -------------------------
backlog = [
    "I returned my shoes two weeks ago and the refund has not arrived!",
    "My parcel says delivered but I never received it.",
    "Do you sell gift cards?",
    "Charged twice for order 8812, I need my money back today.",
]

banner("Overnight backlog: classify, route and draft replies for every ticket")
replies = triage.batch([{"ticket": t} for t in backlog], config={"max_concurrency": 4})

banner("Replies")
for ticket, reply in zip(backlog, replies):
    print(f"\nTICKET: {ticket}\nREPLY : {reply}")

# TRY IT:
#   - Add a new category "warranty" with its own chain. Which lines change?
#     (The TicketInfo Literal, one new chain, and one entry in route().)
