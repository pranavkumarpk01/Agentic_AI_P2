"""
03_output_parsers.py  -  TOPIC 4: output parsers and structured output.

WHAT YOU LEARN
  1. StrOutputParser keeps only the reply text.
  2. Structured output returns a typed object, not a paragraph.
  3. Field types and allowed values are checked for you.

RUN:  python 03_output_parsers.py
NOTE: Part 2 and 3 need a real model (gemini or ollama), not "fake".
"""
from typing import Literal

from pydantic import BaseModel, Field, ValidationError
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from llm import get_model
from util import banner, step

model = get_model()

# ---------------------------------------------------------------------------
banner("PART 1: the string parser")
reply = model.invoke("Name one popular Python web framework. One word only.")
parsed = StrOutputParser().invoke(reply)
print("Without a parser:", type(reply).__name__)                  # an AIMessage object
print("With a parser   :", repr(parsed), "| plain string?", isinstance(parsed, str))


# ---------------------------------------------------------------------------
# You DESCRIBE the fields. The descriptions are instructions to the model.
class Ticket(BaseModel):
    category: Literal["billing", "delivery", "technical", "other"] = Field(
        description="Which team should handle this ticket")
    priority: Literal["low", "medium", "high"] = Field(
        description="How urgent the ticket is for the customer")
    owner_hint: str = Field(description="A short phrase saying who should own it")


banner("PART 2: structured output returns an object")
extractor = (
    ChatPromptTemplate.from_template("Read this support ticket and fill the fields.\n\nTicket: {ticket}")
    | model.with_structured_output(Ticket)
)
result = extractor.invoke(
    {"ticket": "I was charged twice for order 4411 and my rent depends on the refund today!"})

print("Type     :", type(result).__name__)     # Ticket, not str
print("category :", result.category)
print("priority :", result.priority)
print("owner    :", result.owner_hint)
print("As a dict:", result.model_dump())

# ---------------------------------------------------------------------------
banner("PART 3: another schema, an invoice (real example 2)")


class Invoice(BaseModel):
    vendor: str
    date: str = Field(description="Invoice date in YYYY-MM-DD format")
    total: float = Field(description="Total amount as a number, no currency symbol")


invoice_chain = (
    ChatPromptTemplate.from_template("Extract the invoice fields.\n\n{text}")
    | model.with_structured_output(Invoice)
)
print(invoice_chain.invoke({"text": "Invoice from Sri Sai Traders dated 14 Oct 2026. Amount due: Rs 18,450.50"}))

# ---------------------------------------------------------------------------
banner("PART 4: validation catches wrong values (no model needed)")
try:
    Ticket(category="billing", priority="urgent!!!", owner_hint="finance")
except ValidationError as error:
    print("Rejected because priority must be low, medium or high:")
    print(str(error)[:200])

# BREAK IT ON PURPOSE:
#   - Change priority's allowed values to ["P1", "P2"] but leave the field
#     description as it is. Does the model still follow the description?
#   - Remove the Field descriptions. How much worse are the results?
