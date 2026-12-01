# memory/05 - PROCEDURAL memory (remembering HOW to do the job)
# Procedural memory = the agent's own instructions / rules.
# When the user gives feedback, the agent rewrites its instructions and saves them.
# Next time it follows the improved instructions, without anyone editing code.
# Run from the LangGraph folder:  python memory/05_procedural_memory.py
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.store.base import BaseStore
from langgraph.store.memory import InMemoryStore
from common import get_llm, text_of

llm = get_llm()
NAMESPACE = ("email_agent", "procedures")

store = InMemoryStore()
store.put(NAMESPACE, "instructions", {"text": "You write replies to student emails. Be helpful."})


class State(TypedDict):
    email: str
    reply: str
    feedback: str


def write_reply(state: State, *, store: BaseStore) -> dict:
    rules = store.get(NAMESPACE, "instructions").value["text"]    # load current instructions
    reply = llm.invoke(f"{rules}\n\nStudent email:\n{state['email']}\n\nWrite the reply.")
    return {"reply": text_of(reply)}


def has_feedback(state: State) -> str:
    return "learn" if state.get("feedback") else END


def learn(state: State, *, store: BaseStore) -> dict:
    old_rules = store.get(NAMESPACE, "instructions").value["text"]
    new_rules = text_of(llm.invoke(
        f"Current instructions:\n{old_rules}\n\nUser feedback:\n{state['feedback']}\n\n"
        "Rewrite the instructions so they include this feedback. "
        "Return only the new instructions, max 5 short lines."))
    store.put(NAMESPACE, "instructions", {"text": new_rules})     # overwrite = the agent learned
    return {}


builder = StateGraph(State)
builder.add_node("write_reply", write_reply)
builder.add_node("learn", learn)
builder.add_edge(START, "write_reply")
builder.add_conditional_edges("write_reply", has_feedback, ["learn", END])
builder.add_edge("learn", END)
graph = builder.compile(store=store)


def show_rules(title: str) -> None:
    print(f"\n--- {title} ---\n{store.get(NAMESPACE, 'instructions').value['text']}")


if __name__ == "__main__":
    email = "Hi sir, I missed yesterday's LangGraph class. Is there a recording?"

    show_rules("Instructions BEFORE")
    first = graph.invoke({
        "email": email,
        "reply": "",
        "feedback": "Too long. Keep replies under 3 sentences and always sign off as 'Team MicroDegree'.",
    })
    print("\nReply #1:\n", first["reply"])

    show_rules("Instructions AFTER feedback (saved in procedural memory)")

    second = graph.invoke({"email": email, "reply": "", "feedback": ""})
    print("\nReply #2 (same email, new instructions):\n", second["reply"])
