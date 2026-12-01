# memory/02 - Keeping short-term memory small: TRIM vs SUMMARIZE
# Problem: every message is sent to the LLM again, so long chats get slow,
# costly, and finally hit the model's context limit.
#   Strategy 1 - TRIM:      send only the last few messages.
#   Strategy 2 - SUMMARIZE: replace old messages with a short summary.
# Run from the LangGraph folder:  python memory/02_trim_and_summarize.py
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

from typing import Annotated, TypedDict
from langchain_core.messages import HumanMessage, SystemMessage, RemoveMessage, trim_messages
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from common import get_llm, text_of

llm = get_llm()


# ---------------- Strategy 1: TRIM ----------------
class TrimState(TypedDict):
    messages: Annotated[list, add_messages]


def trimmed_chatbot(state: TrimState) -> dict:
    # Everything stays SAVED, but only the last 4 messages are SENT to the LLM.
    recent = trim_messages(
        state["messages"],
        strategy="last",
        token_counter=len,     # count messages instead of tokens (simple for class)
        max_tokens=4,
        start_on="human",      # never start the window with a bot reply
    )
    print(f"   (saved: {len(state['messages'])} messages, sent to LLM: {len(recent)})")
    return {"messages": [llm.invoke(recent)]}


t = StateGraph(TrimState)
t.add_node("chatbot", trimmed_chatbot)
t.add_edge(START, "chatbot")
t.add_edge("chatbot", END)
trim_graph = t.compile(checkpointer=MemorySaver())


# ---------------- Strategy 2: SUMMARIZE ----------------
class SummaryState(TypedDict):
    messages: Annotated[list, add_messages]
    summary: str


def summary_chatbot(state: SummaryState) -> dict:
    history = state["messages"]
    if state.get("summary"):
        history = [SystemMessage(f"Summary of the earlier conversation: {state['summary']}")] + history
    return {"messages": [llm.invoke(history)]}


def should_summarize(state: SummaryState) -> str:
    return "summarize" if len(state["messages"]) > 6 else END


def summarize(state: SummaryState) -> dict:
    old, keep = state["messages"][:-2], state["messages"][-2:]
    text = "\n".join(f"{m.type}: {text_of(m)}" for m in old)
    prompt = (f"Existing summary: {state.get('summary', '')}\n"
              f"New messages:\n{text}\n"
              "Write an updated summary in under 60 words. Keep names and facts.")
    new_summary = text_of(llm.invoke(prompt))
    # RemoveMessage deletes old messages from the saved state.
    return {"summary": new_summary, "messages": [RemoveMessage(id=m.id) for m in old]}


s = StateGraph(SummaryState)
s.add_node("chatbot", summary_chatbot)
s.add_node("summarize", summarize)
s.add_edge(START, "chatbot")
s.add_conditional_edges("chatbot", should_summarize, ["summarize", END])
s.add_edge("summarize", END)
summary_graph = s.compile(checkpointer=MemorySaver())
graph = summary_graph


CONVERSATION = [
    "Hi, I am Priya. I work in the finance team.",
    "I want to learn Docker this month.",
    "Suggest one beginner project idea.",
    "What is a Dockerfile in one line?",
    "What is my name and which team am I in?",   # the important test question
]

if __name__ == "__main__":
    print("=========== STRATEGY 1: TRIM (last 4 messages) ===========")
    cfg = {"configurable": {"thread_id": "trim-demo"}}
    for text in CONVERSATION:
        print(f"\nYou: {text}")
        out = trim_graph.invoke({"messages": [HumanMessage(text)]}, cfg)
        print(f"Bot: {text_of(out['messages'][-1])[:200]}")
    print("\n-> With trimming the bot may FORGET Priya's name: it fell out of the window.")

    print("\n\n=========== STRATEGY 2: SUMMARIZE (when more than 6 messages) ===========")
    cfg = {"configurable": {"thread_id": "summary-demo"}}
    for text in CONVERSATION:
        print(f"\nYou: {text}")
        out = summary_graph.invoke({"messages": [HumanMessage(text)]}, cfg)
        print(f"Bot: {text_of(out['messages'][-1])[:200]}")
        print(f"   (messages kept: {len(out['messages'])}, summary: {out.get('summary') or '-'})")
    print("\n-> With a summary the old facts survive in a few words.")
