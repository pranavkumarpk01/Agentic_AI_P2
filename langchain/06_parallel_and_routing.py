"""
06_parallel_and_routing.py  -  TOPIC 7: parallel steps and routing.

WHAT YOU LEARN
  1. RunnableParallel   : same input, several chains at once, one merged result
  2. RunnablePassthrough: carry the original input forward
  3. RunnableLambda     : wrap any Python function (a business rule) as a block
  4. Routing            : a classifier picks the path, with an "other" path

RUN:  python 06_parallel_and_routing.py
"""
from operator import itemgetter

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnableParallel, RunnablePassthrough

from llm import get_model
from util import banner, step

model = get_model()
parser = StrOutputParser()


def make_chain(template: str):
    """Small helper: a prompt | model | parser chain from one template string."""
    return ChatPromptTemplate.from_template(template) | model | parser


# ---------------------------------------------------------------------------
banner("PART 1: parallel (real example 1: meeting wrap-up)")
transcript = ("Asha: We will ship the beta on Friday. Ravi: I will fix the login bug by Wednesday. "
              "Asha: Decision: we drop the old dashboard. Meena: I will update the docs.")

wrap_up = RunnableParallel(
    summary=make_chain("Summarise this meeting in two sentences:\n{transcript}"),
    actions=make_chain("List who must do what, one per line:\n{transcript}"),
    decisions=make_chain("List the decisions made, one per line:\n{transcript}"),
)
result = wrap_up.invoke({"transcript": transcript})   # the three chains ran at the same time
for name, value in result.items():
    print(f"  [{name}] {value}")

# ---------------------------------------------------------------------------
banner("PART 2: passthrough keeps the original input next to new results")
with_length = RunnablePassthrough.assign(characters=lambda d: len(d["transcript"]))
print(with_length.invoke({"transcript": transcript}))

# ---------------------------------------------------------------------------
banner("PART 3: a business rule as a block (real example 3: approval rule)")
REFUND_LIMIT = 5000


def approval_rule(data: dict) -> dict:
    needs_manager = data["refund_amount"] > REFUND_LIMIT
    return {**data, "needs_manager": needs_manager}


rule = RunnableLambda(approval_rule)
print("  Rs 1200 ->", rule.invoke({"refund_amount": 1200}))
print("  Rs 9000 ->", rule.invoke({"refund_amount": 9000}))

# ---------------------------------------------------------------------------
banner("PART 4: routing (real example 2: support triage)")
LABELS = {"billing", "technical", "other"}


def normalise(text: str) -> str:
    label = text.strip().lower().strip(".")
    return label if label in LABELS else "other"     # anything unexpected -> human


classify = (
    ChatPromptTemplate.from_template(
        "Classify this ticket. Reply with exactly one word: billing, technical or other.\n\n"
        "Ticket: {ticket}")
    | model
    | parser
    | RunnableLambda(normalise)
)

paths = {
    "billing": make_chain("You are a billing agent. Write a short, kind reply about the refund process.\nTicket: {ticket}"),
    "technical": make_chain("You are a support engineer. Suggest two troubleshooting steps.\nTicket: {ticket}"),
}
human = RunnableLambda(lambda info: f"Escalated to a human agent: {info['ticket']}")


def route(info: dict):
    print(f"  router chose: {info['label']}")
    return paths.get(info["label"], human)     # returning a chain means: run it


triage = {"label": classify, "ticket": itemgetter("ticket")} | RunnableLambda(route)

for ticket in ["I was charged twice for my subscription",
               "The app crashes when I open settings",
               "Do you ship to Nepal?"]:
    step(f"Ticket: {ticket}")
    print("  reply:", triage.invoke({"ticket": ticket}))

# BREAK IT ON PURPOSE:
#   - Remove the "other" path (return paths[label]). What happens on a ticket
#     the classifier labels something unexpected?
#   - Time PART 1 vs running the three chains one after another.
