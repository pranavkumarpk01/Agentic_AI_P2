"""Step 2: talk to the Jenkins MCP server WITHOUT any AI.

This shows the two core MCP calls every client (Claude Desktop, VS Code, an agent) makes:
    tools/list  -> "what can you do?"
    tools/call  -> "do this one thing with these arguments"
"""
import asyncio
import json

from mcp import Client

from mcp_connection import server_target

DEMO_JOB = "hello-world"


def show(result) -> None:
    """Print a tool result. MCP returns a list of content blocks; ours are text blocks."""
    for block in result.content:
        print(getattr(block, "text", block))


async def main() -> None:
    async with Client(server_target()) as client:
        # 1) DISCOVERY: ask the server which tools it has
        tools = (await client.list_tools()).tools
        print(f"The server offers {len(tools)} tools:")
        for tool in tools:
            print(f"\n  * {tool.name}: {tool.description.splitlines()[0]}")
            print(f"    input schema: {json.dumps(tool.input_schema.get('properties', {}))}")

        # 2) INVOCATION: call tools by name with JSON arguments
        print("\n=== tools/call list_jobs ===")
        show(await client.call_tool("list_jobs", {}))

        print(f"\n=== tools/call get_job_status(job_name='{DEMO_JOB}') ===")
        show(await client.call_tool("get_job_status", {"job_name": DEMO_JOB}))

        print(f"\n=== tools/call get_build_log(job_name='{DEMO_JOB}') ===")
        show(await client.call_tool("get_build_log", {"job_name": DEMO_JOB}))


if __name__ == "__main__":
    asyncio.run(main())
