# memory/01 - Short-term memory (memory inside ONE conversation)
# A checkpointer saves the state after every step.
# thread_id = which conversation. Same thread_id -> the bot remembers.
# New thread_id -> a fresh conversation with no memory.
# Run from the LangGraph folder:  python memory/01_short_term_memory.py
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))  # lets us use ../common.py

from typing import Annotated, TypedDict
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from common import get_llm, text_of

llm = get_llm()


class State(TypedDict):
    messages: Annotated[list, add_messages]   # new messages are APPENDED, old ones kept


def chatbot(state: State) -> dict:
    # The LLM receives the WHOLE message history, that is what "memory" means here.
    return {"messages": [llm.invoke(state["messages"])]}


builder = StateGraph(State)
builder.add_node("chatbot", chatbot)
builder.add_edge(START, "chatbot")
builder.add_edge("chatbot", END)

# MemorySaver keeps checkpoints in RAM. In production use SqliteSaver / PostgresSaver.
graph = builder.compile(checkpointer=MemorySaver())


def chat(thread_id: str, text: str) -> None:
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke({"messages": [HumanMessage(text)]}, config)
    print(f"\n[{thread_id}] You: {text}")
    print(f"[{thread_id}] Bot: {text_of(result['messages'][-1])}")
    print(f"[{thread_id}] messages stored in this thread: {len(result['messages'])}")


if __name__ == "__main__":
    print("---- Conversation A ----")
    chat("thread-A", "Hi, I am Pranav and I teach DevOps in Bangalore.")
    chat("thread-A", "What is my name and what do I teach?")      # remembers

    print("\n---- Conversation B (new thread_id) ----")
    chat("thread-B", "What is my name?")                          # does NOT know

    # The checkpointer lets you look inside a saved conversation at any time.
    saved = graph.get_state({"configurable": {"thread_id": "thread-A"}})
    print("\nSaved history of thread-A:")
    for m in saved.values["messages"]:
        print(f"  {m.type:>5}: {text_of(m)[:80]}")
