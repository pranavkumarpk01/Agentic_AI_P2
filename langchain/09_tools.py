"""
09_tools.py  -  TOPIC 10: tools and tool calling.

WHAT YOU LEARN
  1. A tool is an ordinary function + a name + a description + typed arguments.
  2. The model only ASKS for a tool. It never runs anything.
  3. YOUR code runs the function and sends the result back as a tool message.
  4. The model then writes the final answer from the real data.

RUN:  python 09_tools.py
NOTE: needs a real model with tool support (gemini, or ollama with llama3.1).
      The three tools live in devops_tools.py and return fake data.
"""
from langchain_core.messages import HumanMessage, ToolMessage

from devops_tools import ALL_TOOLS, get_pod_status
from llm import get_model
from util import banner, step

model = get_model()
tool_by_name = {t.name: t for t in ALL_TOOLS}

# ---------------------------------------------------------------------------
banner("PART 1: what a tool looks like to the model")
for t in ALL_TOOLS:
    print(f"\n  name       : {t.name}")
    print(f"  description: {t.description}")
    print(f"  arguments  : {list(t.args)}")

# ---------------------------------------------------------------------------
banner("PART 2: a tool is just a function. You can call it yourself.")
print(get_pod_status.invoke({"namespace": "payments"}))

# ---------------------------------------------------------------------------
banner("PART 3: the model sees the menu and ASKS for a tool")
model_with_tools = model.bind_tools(ALL_TOOLS)           # attach the menu
question = "What is failing in the payments namespace?"
ai_message = model_with_tools.invoke([HumanMessage(question)])

print("Text reply :", repr(ai_message.text))
print("Tool calls :", ai_message.tool_calls)             # a REQUEST. Nothing has run yet.

# ---------------------------------------------------------------------------
banner("PART 4: your code runs the tool, the model writes the answer")
messages = [HumanMessage(question), ai_message]
for call in ai_message.tool_calls:
    step(f"Running {call['name']} with {call['args']}")
    result = tool_by_name[call["name"]].invoke(call["args"])
    print("  result:", result)
    messages.append(ToolMessage(content=str(result), tool_call_id=call["id"], name=call["name"]))

final = model_with_tools.invoke(messages)
print("\nFinal answer:", final.text)

# ---------------------------------------------------------------------------
banner("PART 5: a question that needs NO tool")
no_tool = model_with_tools.invoke([HumanMessage("In one sentence, what is a Kubernetes Pod?")])
print("Tool calls:", no_tool.tool_calls, "  (empty: the model answered directly)")
print("Answer    :", no_tool.text)

# BREAK IT ON PURPOSE:
#   - In devops_tools.py, rewrite the get_pod_status docstring to "does stuff".
#     Rerun PART 3. Does the model still pick the right tool?
#   - Why must the model NOT be allowed to run the function itself?
