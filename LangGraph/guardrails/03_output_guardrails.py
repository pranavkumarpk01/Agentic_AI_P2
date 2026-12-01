# guardrails/03 - Output guardrails (check the LLM's answer BEFORE the user sees it)
#   1. Format check:  the reply must be valid JSON that matches a Pydantic schema
#   2. Content check: the reply must not leak personal data or banned words
# If a check fails, the error is sent back to the LLM and it tries again (max 3 times).
# Run from the LangGraph folder:  python guardrails/03_output_guardrails.py
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

import re
from typing import Literal, TypedDict
from pydantic import BaseModel, Field, ValidationError
from langgraph.graph import StateGraph, START, END
from common import get_llm, text_of

llm = get_llm(temperature=0)


class Ticket(BaseModel):
    category: Literal["hardware", "software", "access", "network"]
    priority: int = Field(ge=1, le=5, description="1 = low, 5 = critical")
    summary: str = Field(max_length=120)


PII = r"[\w.+-]+@[\w-]+\.[\w.]+|\b[6-9]\d{9}\b"
BANNED_WORDS = ["guaranteed", "lawsuit"]


def strip_fences(raw: str) -> str:
    """LLMs often wrap JSON in ```json ... ``` - remove that wrapper."""
    return raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()


def check_output(raw: str) -> str:
    """Return '' if the output is OK, otherwise a description of the problem."""
    raw = strip_fences(raw)
    try:
        ticket = Ticket.model_validate_json(raw)          # 1. format check
    except ValidationError as e:
        return "Invalid format: " + "; ".join(err["msg"] for err in e.errors())
    if re.search(PII, ticket.summary):                     # 2. content checks
        return "Summary contains personal data (email or phone). Remove it."
    for word in BANNED_WORDS:
        if word in ticket.summary.lower():
            return f"Summary contains the banned word '{word}'."
    return ""


class State(TypedDict):
    complaint: str
    raw_output: str
    error: str
    attempts: int
    ticket: dict


def create_ticket(state: State) -> dict:
    prompt = (
        "Turn this employee complaint into an IT ticket. Reply with JSON only, keys: "
        "category (hardware|software|access|network), priority (1-5), summary (max 120 chars). "
        "Never include emails or phone numbers.\n"
        f"Complaint: {state['complaint']}"
    )
    if state["error"]:
        prompt += f"\nYour last answer was rejected: {state['error']}. Fix it."
    return {"raw_output": text_of(llm.invoke(prompt)), "attempts": state["attempts"] + 1}


def output_guard(state: State) -> dict:
    error = check_output(state["raw_output"])
    print(f"   [guard] attempt {state['attempts']}: {'PASS' if not error else 'FAIL - ' + error}")
    if error:
        return {"error": error}
    return {"error": "", "ticket": Ticket.model_validate_json(strip_fences(state["raw_output"])).model_dump()}


def route(state: State) -> str:
    if not state["error"]:
        return END
    return "create_ticket" if state["attempts"] < 3 else "fallback"


def fallback(state: State) -> dict:
    # Never show a broken answer. Hand over to a human instead.
    return {"ticket": {"category": "software", "priority": 3, "summary": "Needs manual review"}}


builder = StateGraph(State)
builder.add_node("create_ticket", create_ticket)
builder.add_node("output_guard", output_guard)
builder.add_node("fallback", fallback)
builder.add_edge(START, "create_ticket")
builder.add_edge("create_ticket", "output_guard")
builder.add_conditional_edges("output_guard", route, ["create_ticket", "fallback", END])
builder.add_edge("fallback", END)
graph = builder.compile()


if __name__ == "__main__":
    print("PART 1: the guard on hand-written outputs (no LLM)")
    samples = [
        '{"category": "network", "priority": 4, "summary": "Wifi drops every 10 minutes on floor 3"}',
        '{"category": "coffee machine", "priority": 9, "summary": "Broken"}',
        '{"category": "access", "priority": 2, "summary": "Reset password, call 9876543210"}',
        "Sure! Here is your ticket: network, high priority",
    ]
    for s in samples:
        print(f"\n  output: {s}\n  result: {check_output(s) or 'PASS'}")

    print("\n\nPART 2: the guard inside a graph with Gemini")
    complaint = ("I'm Priya (priya@company.com, 9876543210). I can't log in to the payroll "
                 "portal since yesterday and salaries are due tomorrow!")
    out = graph.invoke({"complaint": complaint, "raw_output": "", "error": "", "attempts": 0, "ticket": {}})
    print("\nFinal ticket shown to the user:", out["ticket"])
