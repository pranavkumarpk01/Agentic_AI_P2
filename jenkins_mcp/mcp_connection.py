"""Decides HOW the client connects to the Jenkins MCP server.

- MCP_SERVER_URL empty  -> stdio: start jenkins_mcp_server.py as a child process on this machine.
- MCP_SERVER_URL set    -> HTTP: connect to an already running server (e.g. the Docker container).
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from mcp import StdioServerParameters

load_dotenv()
HERE = Path(__file__).parent


def server_target():
    url = os.getenv("MCP_SERVER_URL", "").strip()
    if url:
        print(f"[connecting to MCP server over HTTP: {url}]\n")
        return url
    print("[starting jenkins_mcp_server.py locally over stdio]\n")
    return StdioServerParameters(
        command=sys.executable,  # the Python of your active .venv
        args=[str(HERE / "jenkins_mcp_server.py")],
        env=dict(os.environ),    # pass JENKINS_* settings to the server process
    )
