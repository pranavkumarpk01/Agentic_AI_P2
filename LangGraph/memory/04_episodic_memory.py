# memory/04 - EPISODIC memory (remembering past experiences)
# Semantic memory = facts ("Pranav is vegetarian").
# Episodic memory = past EVENTS and how they went ("last time the VPN broke, X fixed it").
# The agent finds similar past episodes and uses them as examples for the new problem.
# Run from the LangGraph folder:  python memory/04_episodic_memory.py
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.store.base import BaseStore
from langgraph.store.memory import InMemoryStore
from common import get_llm, text_of

llm = get_llm()
NAMESPACE = ("it_helpdesk", "episodes")

store = InMemoryStore()
# Episodes from the past: problem -> what fixed it -> did it work?
store.put(NAMESPACE, "ep1", {"problem": "VPN not connecting after laptop update",
                             "fix": "Reinstalled the VPN client and cleared the DNS cache",
                             "outcome": "worked"})
store.put(NAMESPACE, "ep2", {"problem": "Outlook not syncing emails",
                             "fix": "Removed and re-added the mail account",
                             "outcome": "worked"})
store.put(NAMESPACE, "ep3", {"problem": "VPN not connecting from home wifi",
                             "fix": "Restarted the home router",
                             "outcome": "did not work"})


def similarity(a: str, b: str) -> int:
    """Count shared words. Real systems use embeddings; this keeps the idea visible."""
    return len(set(a.lower().split()) & set(b.lower().split()))


class State(TypedDict):
    problem: str
    past_episodes: list[str]
    answer: str


def recall(state: State, *, store: BaseStore) -> dict:
    episodes = [item.value for item in store.search(NAMESPACE)]
    episodes.sort(key=lambda e: similarity(e["problem"], state["problem"]), reverse=True)
    top = [f"Problem: {e['problem']} | Fix: {e['fix']} | Outcome: {e['outcome']}"
           for e in episodes[:2] if similarity(e["problem"], state["problem"]) > 0]
    return {"past_episodes": top}


def solve(state: State) -> dict:
    examples = "\n".join(state["past_episodes"]) or "No similar past cases."
    prompt = (f"You are an IT helpdesk agent.\nSimilar past cases:\n{examples}\n\n"
              f"New problem: {state['problem']}\n"
              "Suggest the fix that worked before. Avoid fixes that did not work. Max 3 sentences.")
    return {"answer": text_of(llm.invoke(prompt))}


def save_episode(state: State, *, store: BaseStore) -> dict:
    # In real life you save the outcome AFTER the user confirms it worked.
    key = f"ep{len(store.search(NAMESPACE)) + 1}"
    store.put(NAMESPACE, key, {"problem": state["problem"], "fix": state["answer"][:120],
                               "outcome": "pending user feedback"})
    return {}


builder = StateGraph(State)
builder.add_node("recall", recall)
builder.add_node("solve", solve)
builder.add_node("save_episode", save_episode)
builder.add_edge(START, "recall")
builder.add_edge("recall", "solve")
builder.add_edge("solve", "save_episode")
builder.add_edge("save_episode", END)
graph = builder.compile(store=store)


if __name__ == "__main__":
    problem = "My VPN is not connecting since this morning"
    result = graph.invoke({"problem": problem, "past_episodes": [], "answer": ""})
    print("New problem:", problem)
    print("\nRecalled episodes (most similar first):")
    for e in result["past_episodes"]:
        print("  -", e)
    print("\nAgent answer:\n", result["answer"])
    print(f"\nEpisodes in memory now: {len(store.search(NAMESPACE))} (the new one was saved)")
