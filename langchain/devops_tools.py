"""
devops_tools.py  -  three FAKE DevOps tools shared by lessons 09, 10, 11 and 13.

They return made-up data so the whole class can practise without a cluster.
The important part is the shape of a tool (topic 10):
  - an ordinary Python function
  - type hints on every argument
  - a docstring that tells the MODEL what the tool does and when to use it
"""
from langchain_core.tools import tool


@tool
def get_pod_status(namespace: str) -> str:
    """Return the status of all pods in a Kubernetes namespace.
    Use this first when someone asks what is failing or unhealthy."""
    data = {
        "payments": "payments-api: CrashLoopBackOff (restarts: 14); payments-worker: Running; payments-db: Running",
        "orders": "orders-api: Running; orders-worker: Running",
    }
    return data.get(namespace, f"No pods found in namespace '{namespace}'.")


@tool
def get_recent_logs(service: str, lines: int = 5) -> str:
    """Return the most recent log lines for one service.
    Use this after you know which service is unhealthy, to find the cause."""
    logs = {
        "payments-api": [
            "ERROR connect to payments-db:5432 timed out",
            "ERROR connect to payments-db:5432 timed out",
            "WARN  retrying in 5s",
            "ERROR connection pool exhausted (max=10)",
            "FATAL exiting: cannot reach database",
        ]
    }
    selected = logs.get(service, [f"No logs found for '{service}'."])
    return "\n".join(selected[-lines:])


@tool
def estimate_node_cost(hours: int, hourly_rate_usd: float) -> float:
    """Estimate the cost in US dollars of running one node for a number of hours."""
    return round(hours * hourly_rate_usd, 2)


ALL_TOOLS = [get_pod_status, get_recent_logs, estimate_node_cost]
