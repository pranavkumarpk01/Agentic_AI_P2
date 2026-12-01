"""
10_agent_from_scratch.py  -  TOPIC 11 (Module 7): an agent built from LCEL.

WHAT YOU LEARN
  An agent is a model in a LOOP:
      REASON  : the model decides what it needs next
      ACT     : your code runs the tool it asked for
      OBSERVE : the result is added to the conversation
  ...repeat until the model asks for no tool. That reply is the final answer.

The model step is an LCEL chain (prompt | model-with-tools). The loop around
it is about ten lines of ordinary Python. Nothing is hidden.

RUN:  python 10_agent_from_scratch.py
NOTE: needs a real model with tool support.
"""
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from devops_tools import ALL_TOOLS
from llm import get_model
from util import banner

MAX_STEPS = 6                                            # guardrail: no endless loops
tool_by_name = {t.name: t for t in ALL_TOOLS}

# The REASON step is an LCEL chain, exactly like topic 5.
agent_step = (
    ChatPromptTemplate.from_messages([
        ("system",
         "You are an on-call SRE assistant. Use the tools to check facts. "
         "Never guess pod status or log lines. When you know enough, answer briefly."),
        MessagesPlaceholder("messages"),
    ])
    | get_model().bind_tools(ALL_TOOLS)
)


def run_agent(question: str) -> str:
    messages = [HumanMessage(question)]

    for step_number in range(1, MAX_STEPS + 1):
        # ---- REASON -------------------------------------------------------
        ai_message = agent_step.invoke({"messages": messages})
        messages.append(ai_message)

        if not ai_message.tool_calls:                    # no tool asked -> we are done
            print(f"  step {step_number}  FINAL ANSWER")
            return ai_message.text

        # ---- ACT + OBSERVE ------------------------------------------------
        for call in ai_message.tool_calls:
            print(f"  step {step_number}  REASON -> ACT     {call['name']}({call['args']})")
            tool = tool_by_name.get(call["name"])
            result = tool.invoke(call["args"]) if tool else f"Unknown tool {call['name']}"
            print(f"  step {step_number}  OBSERVE          {str(result).replace(chr(10), ' | ')[:90]}")
            messages.append(ToolMessage(content=str(result), tool_call_id=call["id"], name=call["name"]))

    return "Stopped: step limit reached before the agent could answer."


banner("Question 1 (needs two tools in a row)")
print("  Q: What is failing in payments, and what is the likely cause?")
print("  A:", run_agent("What is failing in payments, and what is the likely cause?"))

banner("Question 2 (needs a calculation tool)")
print("  Q: What does running one node for 72 hours cost at $0.40 per hour?")
print("  A:", run_agent("What does running one node for 72 hours cost at $0.40 per hour?"))

banner("Question 3 (needs no tool)")
print("  Q: In one sentence, what is a Pod?")
print("  A:", run_agent("In one sentence, what is a Pod?"))

# BREAK IT ON PURPOSE:
#   - Set MAX_STEPS = 1 and rerun Question 1. What does the guardrail do?
#   - Remove the system prompt's "Never guess". Does the agent still check?
#   - Add a fourth tool in devops_tools.py. Which lines in THIS file change?
#     (None: the loop is generic.)
