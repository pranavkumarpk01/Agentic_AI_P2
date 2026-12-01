"""
13_scenario_incident_assistant.py  -  SCENARIO 2: on-call helper for a DevOps team.

Blocks used (numbers are the topics):
  tools (10) + agent loop (11) + memory (9) + guardrails + tracing (8)

Guardrails in this file:
  - the tools are READ-ONLY (see devops_tools.py)
  - recursion_limit caps the number of steps
  - every tool call is printed, so a human can audit what the agent did

RUN:  python 13_scenario_incident_assistant.py
NOTE: needs a real model with tool support.
"""
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from devops_tools import ALL_TOOLS
from llm import get_model
from util import banner

agent = create_agent(
    model=get_model(),
    tools=ALL_TOOLS,
    system_prompt=(
        "You are an on-call SRE assistant for the payments team. Always check with a tool "
        "before stating a fact about the system. Keep answers under four sentences."
    ),
    checkpointer=InMemorySaver(),
)

CONFIG = {"configurable": {"thread_id": "incident-2026-10-30"}, "recursion_limit": 12}


def ask(question: str) -> None:
    print(f"\nENGINEER: {question}")
    final = ""
    for state in agent.stream({"messages": [{"role": "user", "content": question}]},
                              config=CONFIG, stream_mode="values"):
        message = state["messages"][-1]
        if isinstance(message, AIMessage) and message.tool_calls:
            for call in message.tool_calls:
                print(f"   [tool request] {call['name']}({call['args']})")
        elif isinstance(message, ToolMessage):
            print(f"   [tool result ] {str(message.content).replace(chr(10), ' | ')[:90]}")
        elif isinstance(message, AIMessage):
            final = message.text
    print(f"ASSISTANT: {final}")


banner("An incident conversation on ONE thread (memory carries the context)")
ask("Users report payment failures. What is unhealthy in the payments namespace?")
ask("Why is it failing? Check its last 5 log lines.")
ask("If we add one more node for 12 hours at $0.45 per hour, what does it cost?")

# TRY IT:
#   - Ask "Please restart payments-api." The agent has NO restart tool.
#     What does it say, and why is that the safe design?
#   - Add a restart tool, then discuss where a human approval step must go.
