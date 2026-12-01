# memory/03 - Long-term memory (SEMANTIC memory = facts about the user)
# Short-term memory lives inside one thread. Long-term memory lives in a STORE
# and is shared across ALL threads of the same user.
#   1. remember: the LLM pulls durable facts out of the user's message -> saved in the store
#   2. respond:  facts are loaded from the store and given to the LLM
# Run from the LangGraph folder:  python memory/03_long_term_memory.py
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

import uuid
from typing import Annotated, TypedDict
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.store.base import BaseStore
from langgraph.store.memory import InMemoryStore
from common import get_llm, text_of

llm = get_llm(temperature=0)


class Facts(BaseModel):
    facts: list[str] = Field(description="Lasting facts about the user, e.g. name, city, diet, "
                                         "job, preferences. Empty list if there are none.")


class State(TypedDict):
    messages: Annotated[list, add_messages]


def remember(state: State, config: RunnableConfig, *, store: BaseStore) -> dict:
    user_id = config["configurable"]["user_id"]
    namespace = ("users", user_id, "facts")          # like a folder path inside the store
    message = text_of(state["messages"][-1])
    found = llm.with_structured_output(Facts).invoke(
        f"Extract lasting facts about the user from this message:\n{message}")
    for fact in found.facts:
        store.put(namespace, str(uuid.uuid4()), {"fact": fact})   # save each fact
        print(f"   [memory saved] {fact}")
    return {}


def respond(state: State, config: RunnableConfig, *, store: BaseStore) -> dict:
    user_id = config["configurable"]["user_id"]
    items = store.search(("users", user_id, "facts"))             # load all facts
    facts = "\n".join(f"- {item.value['fact']}" for item in items) or "nothing yet"
    system = SystemMessage(f"You are a helpful assistant. What you know about this user:\n{facts}")
    return {"messages": [llm.invoke([system] + state["messages"])]}


builder = StateGraph(State)
builder.add_node("remember", remember)
builder.add_node("respond", respond)
builder.add_edge(START, "remember")
builder.add_edge("remember", "respond")
builder.add_edge("respond", END)

store = InMemoryStore()   # in production: PostgresStore, Redis, a vector DB ...
graph = builder.compile(checkpointer=MemorySaver(), store=store)


def chat(user_id: str, thread_id: str, text: str) -> None:
    config = {"configurable": {"user_id": user_id, "thread_id": thread_id}}
    print(f"\n[user={user_id} thread={thread_id}] You: {text}")
    result = graph.invoke({"messages": [HumanMessage(text)]}, config)
    print(f"Bot: {text_of(result['messages'][-1])[:300]}")


if __name__ == "__main__":
    print("---- Monday: first conversation ----")
    chat("pranav", "monday", "Hi! I'm Pranav, I live in Jayanagar and I'm vegetarian.")

    print("\n---- Friday: a NEW conversation (new thread), same user ----")
    chat("pranav", "friday", "Suggest a place for dinner tonight.")   # uses saved facts

    print("\n---- Another user: their memory is separate ----")
    chat("ravi", "friday", "Suggest a place for dinner tonight.")     # knows nothing about Ravi

    print("\nEverything saved in the store for pranav:")
    for item in store.search(("users", "pranav", "facts")):
        print("  -", item.value["fact"])
