"""
Jenkins MCP Server
==================

A small MCP server that lets an AI assistant talk to Jenkins.

It exposes 4 tools:
    1. list_jobs        -> which jobs exist and their current colour/status
    2. get_job_status   -> details of one job and its last build
    3. trigger_build    -> start a new build (only if JENKINS_ALLOW_BUILDS=true)
    4. get_build_log    -> the console output of a build (to explain failures)

The server does NOT contain any AI. It only:
    - describes its tools (name + description + input schema)
    - runs a tool when a client asks, by calling the Jenkins REST API
    - returns the result as text/JSON

Run it two ways:
    python jenkins_mcp_server.py               # stdio   (client starts it as a subprocess)
    MCP_TRANSPORT=http python jenkins_mcp_server.py   # HTTP  (http://localhost:8000/mcp, used in Docker)
"""

import os
from urllib.parse import quote

import requests
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

load_dotenv()

# ---------------------------------------------------------------------------
# 1. Configuration (all secrets come from environment variables / .env)
# ---------------------------------------------------------------------------
JENKINS_URL = os.getenv("JENKINS_URL", "http://localhost:8080").rstrip("/")
JENKINS_USER = os.getenv("JENKINS_USER", "")
JENKINS_API_TOKEN = os.getenv("JENKINS_API_TOKEN", "")
# Safety switch: write actions are OFF unless you turn them on on purpose.
ALLOW_BUILDS = os.getenv("JENKINS_ALLOW_BUILDS", "false").lower() == "true"
MAX_LOG_CHARS = 4000  # keep tool output small so it fits in the LLM context

# ---------------------------------------------------------------------------
# 2. A tiny Jenkins REST helper
# ---------------------------------------------------------------------------
session = requests.Session()
session.auth = (JENKINS_USER, JENKINS_API_TOKEN)  # HTTP Basic auth: user + API token


def job_path(job_name: str) -> str:
    """'my-job' -> '/job/my-job'. 'team/app' (a job inside a folder) -> '/job/team/job/app'."""
    return "".join(f"/job/{quote(part)}" for part in job_name.strip("/").split("/"))


def jenkins_get(path: str, params: dict | None = None) -> requests.Response:
    response = session.get(f"{JENKINS_URL}{path}", params=params, timeout=15)
    response.raise_for_status()
    return response


def friendly_error(error: Exception) -> str:
    """Turn Python/HTTP errors into short messages the LLM (and students) can understand."""
    if isinstance(error, requests.HTTPError) and error.response is not None:
        code = error.response.status_code
        if code == 401:
            return "Error 401: Jenkins rejected the login. Check JENKINS_USER and JENKINS_API_TOKEN."
        if code == 403:
            return "Error 403: this Jenkins user is not allowed to do that."
        if code == 404:
            return "Error 404: not found. Check the job name (use list_jobs) or the build number."
        return f"Error {code} from Jenkins: {error.response.text[:200]}"
    if isinstance(error, requests.ConnectionError):
        return f"Cannot reach Jenkins at {JENKINS_URL}. Is the Jenkins container running?"
    return f"Unexpected error: {error}"


# Jenkins describes job state with a colour. Translate it for humans.
COLOR_MEANING = {
    "blue": "SUCCESS", "red": "FAILED", "yellow": "UNSTABLE", "grey": "NEVER BUILT",
    "notbuilt": "NEVER BUILT", "disabled": "DISABLED", "aborted": "ABORTED",
}


def describe_color(color: str | None) -> str:
    if not color:
        return "UNKNOWN"
    running = color.endswith("_anime")  # "_anime" means a build is running right now
    status = COLOR_MEANING.get(color.replace("_anime", ""), color.upper())
    return f"{status} (build running now)" if running else status


# ---------------------------------------------------------------------------
# 3. The MCP server and its tools
#    The docstring of each function becomes the tool DESCRIPTION the LLM reads.
#    The type hints become the tool INPUT SCHEMA.
# ---------------------------------------------------------------------------
mcp = MCPServer(
    name="jenkins",
    instructions="Tools to inspect and run Jenkins CI jobs. Use list_jobs first to learn job names.",
)


@mcp.tool()
def list_jobs() -> list[dict]:
    """List all Jenkins jobs with their current status (SUCCESS, FAILED, NEVER BUILT, ...)."""
    try:
        data = jenkins_get("/api/json", params={"tree": "jobs[name,url,color]"}).json()
    except Exception as error:
        return [{"error": friendly_error(error)}]
    return [
        {"name": job["name"], "status": describe_color(job.get("color")), "url": job["url"]}
        for job in data.get("jobs", [])
    ]


@mcp.tool()
def get_job_status(job_name: str) -> dict:
    """Get details of one Jenkins job: its last build number, result, duration and time.

    Args:
        job_name: exact job name as shown by list_jobs, e.g. "hello-world".
    """
    tree = (
        "name,color,buildable,"
        "lastBuild[number,result,building,duration,timestamp,url],"
        "lastSuccessfulBuild[number],lastFailedBuild[number]"
    )
    try:
        job = jenkins_get(f"{job_path(job_name)}/api/json", params={"tree": tree}).json()
    except Exception as error:
        return {"error": friendly_error(error)}

    last = job.get("lastBuild") or {}
    return {
        "job": job["name"],
        "status": describe_color(job.get("color")),
        "last_build_number": last.get("number"),
        "last_build_result": "RUNNING" if last.get("building") else last.get("result"),
        "last_build_duration_seconds": round(last.get("duration", 0) / 1000, 1),
        "last_build_url": last.get("url"),
        "last_successful_build": (job.get("lastSuccessfulBuild") or {}).get("number"),
        "last_failed_build": (job.get("lastFailedBuild") or {}).get("number"),
    }


@mcp.tool()
def trigger_build(job_name: str) -> str:
    """Start a new build of a Jenkins job. Only works if the server owner enabled builds.

    Args:
        job_name: exact job name as shown by list_jobs.
    """
    if not ALLOW_BUILDS:
        return "Triggering builds is disabled on this server (set JENKINS_ALLOW_BUILDS=true to enable)."
    try:
        # With an API token, Jenkins does not need a CSRF 'crumb' for this POST.
        response = session.post(f"{JENKINS_URL}{job_path(job_name)}/build", timeout=15)
        response.raise_for_status()
    except Exception as error:
        return friendly_error(error)
    # Jenkins answers 201 and puts the build in a queue first.
    return f"Build of '{job_name}' was queued. Check it in a few seconds with get_job_status."


@mcp.tool()
def get_build_log(job_name: str, build_number: int = 0) -> str:
    """Get the console log of a build, to see what happened or why it failed.

    Args:
        job_name: exact job name as shown by list_jobs.
        build_number: which build to read. Use 0 (the default) for the latest build.
    """
    build = str(build_number) if build_number > 0 else "lastBuild"
    try:
        log = jenkins_get(f"{job_path(job_name)}/{build}/consoleText").text
    except Exception as error:
        return friendly_error(error)
    if len(log) > MAX_LOG_CHARS:  # keep the END of the log: that is where errors usually are
        log = "...(log shortened)...\n" + log[-MAX_LOG_CHARS:]
    return log


# ---------------------------------------------------------------------------
# 4. Start the server
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if os.getenv("MCP_TRANSPORT", "stdio") == "http":
        # 0.0.0.0 so that it is reachable from outside the Docker container
        mcp.run("streamable-http", host="0.0.0.0", port=int(os.getenv("MCP_PORT", "8000")))
    else:
        mcp.run()  # stdio: the client starts this script and talks via stdin/stdout
