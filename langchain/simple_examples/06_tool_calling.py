# 06 - Tool calling
# Gemini can ask us to run a Python function (a "tool"). We run it and send the result back.
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from common import get_llm


@tool
def add_numbers(a: int, b: int) -> int:
    """Add two integers and return the sum."""
    return a + b


@tool
def get_weather(city: str) -> str:
    """Get the current weather for a city (demo data)."""
    return f"It is 28 C and sunny in {city}."


tools = {t.name: t for t in [add_numbers, get_weather]}
llm = get_llm(temperature=0).bind_tools(list(tools.values()))  # tell Gemini which tools exist

messages = [HumanMessage(content="What is 12 + 30? Also, what's the weather in Chennai?")]
print(f"BEFORE: {len(messages)} message (your question)")

ai_message = llm.invoke(messages)
messages.append(ai_message)

# While Gemini keeps asking for tools, run them and send the results back
while ai_message.tool_calls:
    for call in ai_message.tool_calls:
        print(f"Gemini asked for: {call['name']} with {call['args']}")
        result = tools[call["name"]].invoke(call["args"])
        messages.append(ToolMessage(content=str(result), tool_call_id=call["id"]))
    ai_message = llm.invoke(messages)
    messages.append(ai_message)

print(f"\nAFTER: {len(messages)} messages in total")
print("Final answer:", ai_message.content)
