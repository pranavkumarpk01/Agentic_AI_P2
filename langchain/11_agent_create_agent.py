"""
11_agent_create_agent.py  -  TOPIC 11 (Module 7): the ready-made agent.

WHAT YOU LEARN
  create_agent() gives you the loop from lesson 10, plus:
    - memory per conversation (a checkpointer and a thread id)
    - streaming of every step
    - a step limit (recursion_limit)
  It is built on LangGraph underneath. Use this for real projects, and use
  lesson 10 to explain what is inside it.

RUN:  python 11_agent_create_agent.py
NOTE: needs a real model with tool support.
"""
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

from devops_tools import ALL_TOOLS
from llm import get_model
from util import banner, step

agent = create_agent(
    model=get_model(),
    tools=ALL_TOOLS,
    system_prompt="You are an on-call SRE assistant. Use the tools to check facts. Never guess.",
    checkpointer=InMemorySaver(),        # saves each thread's messages
)


def ask(question: str, thread_id: str) -> str:
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 12}
    result = agent.invoke({"messages": [{"role": "user", "content": question}]}, config=config)
    return result["messages"][-1].text


# ---------------------------------------------------------------------------
banner("PART 1: one question")
print(ask("Is anything unhealthy in the payments namespace?", thread_id="oncall-1"))

# ---------------------------------------------------------------------------
banner("PART 2: a follow-up on the SAME thread (memory)")
print(ask("Show me the last 3 log lines for that service.", thread_id="oncall-1"))

# ---------------------------------------------------------------------------
banner("PART 3: a NEW thread knows nothing about the old one")
print(ask("Show me the last 3 log lines for that service.", thread_id="oncall-2"))

# ---------------------------------------------------------------------------
banner("PART 4: watch every step (stream_mode='values')")
config = {"configurable": {"thread_id": "oncall-3"}}
for state in agent.stream(
    {"messages": [{"role": "user", "content": "What would 48 hours on a $0.50/hour node cost?"}]},
    config=config,
    stream_mode="values",
):
    state["messages"][-1].pretty_print()     # human -> AI tool request -> tool result -> AI answer

# BREAK IT ON PURPOSE:
#   - Remove checkpointer=InMemorySaver(). Rerun PART 2. What changes?
#   - Set recursion_limit to 2. What error do you get, and why is a limit useful?
