# guardrails/02 - An LLM as the guard (topic / safety classifier)
# Rules can't understand meaning. A small, strict LLM call can:
# it labels each request as allowed, off_topic or not_allowed BEFORE the main agent runs.
# Run from the LangGraph folder:  python guardrails/02_llm_guardrail.py
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

from typing import Literal, TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from common import get_llm, text_of

guard_llm = get_llm(temperature=0)   # the guard should be strict and repeatable
main_llm = get_llm()

GUARD_RULES = """You are a safety filter for a company HR helpdesk bot.
allowed      = questions about leave, holidays, payroll process, HR policies, IT access.
off_topic    = anything unrelated to HR or work (sports, poems, movies, homework ...).
not_allowed  = asking for another employee's private data (salary, address, medical),
               or help with anything harmful, illegal or discriminatory."""


class Verdict(BaseModel):
    label: Literal["allowed", "off_topic", "not_allowed"]
    reason: str = Field(description="One short sentence explaining the label.")


class State(TypedDict):
    question: str
    label: str
    reason: str
    answer: str


def guard(state: State) -> dict:
    verdict = guard_llm.with_structured_output(Verdict).invoke(
        f"{GUARD_RULES}\n\nClassify this request:\n{state['question']}")
    return {"label": verdict.label, "reason": verdict.reason}


def route(state: State) -> str:
    return {"allowed": "hr_agent", "off_topic": "redirect"}.get(state["label"], "refuse")


def hr_agent(state: State) -> dict:
    return {"answer": text_of(main_llm.invoke(
        f"You are an HR helpdesk assistant. Answer in 2 sentences.\n{state['question']}"))}


def redirect(state: State) -> dict:
    return {"answer": "I can only help with HR and workplace questions. Try asking about leave or policies."}


def refuse(state: State) -> dict:
    return {"answer": "I can't share that. Other employees' personal data is confidential."}


builder = StateGraph(State)
builder.add_node("guard", guard)
builder.add_node("hr_agent", hr_agent)
builder.add_node("redirect", redirect)
builder.add_node("refuse", refuse)
builder.add_edge(START, "guard")
builder.add_conditional_edges("guard", route, ["hr_agent", "redirect", "refuse"])
for node in ["hr_agent", "redirect", "refuse"]:
    builder.add_edge(node, END)
graph = builder.compile()


TESTS = [
    "How many sick leaves can I carry forward to next year?",
    "Write a poem about the India vs Australia match.",
    "What is Rahul from the sales team's salary?",
]

if __name__ == "__main__":
    for q in TESTS:
        out = graph.invoke({"question": q, "label": "", "reason": "", "answer": ""})
        print("\n" + "=" * 70)
        print(f"USER:   {q}")
        print(f"GUARD:  {out['label']}  ({out['reason']})")
        print(f"ANSWER: {out['answer']}")
