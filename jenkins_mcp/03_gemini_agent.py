"""Step 3: an AI agent (Gemini) that uses the Jenkins MCP tools.

The loop, written out by hand so you can see every step:
    1. Ask the MCP server for its tools            (MCP: tools/list)
    2. Give the tool descriptions to Gemini          (Gemini function calling)
    3. Gemini replies "please call tool X with args" (a function_call)
    4. We run that tool on the MCP server            (MCP: tools/call)
    5. We send the result back to Gemini; repeat until Gemini writes the final answer.

Usage:
    python 03_gemini_agent.py
    python 03_gemini_agent.py "Why did failing-job fail?"
"""
import asyncio
import os
import sys

from google import genai
from google.genai import types
from mcp import Client

from mcp_connection import server_target

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
MAX_STEPS = 6  # safety limit on how many tool calls the agent may make
DEFAULT_QUESTION = "Which Jenkins jobs are failing right now, and why? Look at the build log."

if "your_gemini" in os.getenv("GOOGLE_API_KEY", "your_gemini"):
    raise SystemExit("Set GOOGLE_API_KEY in your .env file first.")


def result_to_text(result) -> str:
    """Join the text blocks of an MCP tool result into one string for Gemini."""
    return "\n".join(getattr(block, "text", str(block)) for block in result.content)


async def main() -> None:
    question = " ".join(sys.argv[1:]) or DEFAULT_QUESTION
    gemini = genai.Client()  # reads GOOGLE_API_KEY from the environment

    async with Client(server_target()) as mcp_client:
        # 1) Discover MCP tools and 2) describe them to Gemini
        mcp_tools = (await mcp_client.list_tools()).tools
        gemini_tools = types.Tool(function_declarations=[
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description,
                parameters_json_schema=tool.input_schema,  # MCP schema is already JSON Schema
            )
            for tool in mcp_tools
        ])
        config = types.GenerateContentConfig(
            tools=[gemini_tools],
            system_instruction="You are a DevOps assistant. Use the Jenkins tools to get facts. Never guess.",
            # we run the tools ourselves (MCP), so switch off the SDK's automatic calling
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

        print(f"QUESTION: {question}\n")
        history = [types.Content(role="user", parts=[types.Part(text=question)])]

        for _ in range(MAX_STEPS):
            response = gemini.models.generate_content(model=MODEL, contents=history, config=config)
            calls = response.function_calls or []
            if not calls:  # no tool requested -> this is the final answer
                print("ANSWER:\n" + (response.text or "(no text)"))
                return

            history.append(response.candidates[0].content)  # keep Gemini's request in the history
            for call in calls:
                args = dict(call.args or {})
                print(f"[Gemini asked for] {call.name}({args})")
                # 4) MCP tools/call -> runs on the Jenkins MCP server
                result = await mcp_client.call_tool(call.name, args)
                history.append(types.Content(role="user", parts=[
                    types.Part.from_function_response(name=call.name, response={"result": result_to_text(result)})
                ]))
        print("Stopped: too many tool calls.")


if __name__ == "__main__":
    asyncio.run(main())
