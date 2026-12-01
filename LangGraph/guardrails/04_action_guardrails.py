# guardrails/04 - Action guardrails (control what the agent is allowed to DO)
#   1. Allowlist:      the agent only gets the tools it needs (no delete_employee tool at all)
#   2. Input checks:   each tool validates its own arguments (max 10 leave days)
#   3. Human approval: risky tools pause the graph until a human says yes or no
# Run from the LangGraph folder:  python guardrails/04_action_guardrails.py
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

from typing import Annotated, Literal, TypedDict
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import Command, interrupt
from common import get_llm, text_of

LEAVE_BALANCE = {"E101": 12}


@tool
def check_leave_balance(employee_id: str) -> str:
    """Check how many leave days an employee has left. Safe: read-only."""
    return f"{employee_id} has {LEAVE_BALANCE.get(employee_id, 0)} leave days left."


@tool
def apply_leave(employee_id: str, days: int, reason: str) -> str:
    """Apply leave for an employee. RISKY: changes data."""
    if not 1 <= days <= 10:                                  # 2. argument check
        return "Rejected: days must be between 1 and 10."
    if days > LEAVE_BALANCE.get(employee_id, 0):
        return "Rejected: not enough leave balance."
    LEAVE_BALANCE[employee_id] -= days
    return f"Leave applied: {days} days for {employee_id}. New balance: {LEAVE_BALANCE[employee_id]}."


tools = [check_leave_balance, apply_leave]          # 1. allowlist: only these two exist
RISKY_TOOLS = {"apply_leave"}
llm = get_llm(temperature=0).bind_tools(tools)


class State(TypedDict):
    messages: Annotated[list, add_messages]


def agent(state: State) -> dict:
    return {"messages": [llm.invoke(state["messages"])]}


def approval_gate(state: State) -> Command[Literal["tools", "agent"]]:
    calls = state["messages"][-1].tool_calls
    risky = [c for c in calls if c["name"] in RISKY_TOOLS]
    if not risky:
        return Command(goto="tools")                         # safe tools run directly
    decision = interrupt({"needs_approval": risky})          # 3. pause for a human
    if decision == "yes":
        return Command(goto="tools")
    rejected = [ToolMessage(content="A human reviewer rejected this action.", tool_call_id=c["id"])
                for c in calls]
    return Command(goto="agent", update={"messages": rejected})


builder = StateGraph(State)
builder.add_node("agent", agent)
builder.add_node("approval_gate", approval_gate)
builder.add_node("tools", ToolNode(tools))
builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", tools_condition, {"tools": "approval_gate", END: END})
builder.add_edge("tools", "agent")
graph = builder.compile(checkpointer=MemorySaver())   # needed so the graph can pause and resume


def run(request: str, thread_id: str) -> None:
    config = {"configurable": {"thread_id": thread_id}}
    print("\n" + "=" * 70 + f"\nUSER: {request}")
    result = graph.invoke({"messages": [HumanMessage(request)]}, config)
    while "__interrupt__" in result:                          # the graph is paused
        for call in result["__interrupt__"][0].value["needs_approval"]:
            print(f"\n  APPROVAL NEEDED -> {call['name']}({call['args']})")
        decision = input("  Approve? (yes/no): ").strip().lower()
        result = graph.invoke(Command(resume=decision), config)
    for m in result["messages"]:
        if m.type == "tool":
            print(f"  [tool] {m.content}")
    print(f"AGENT: {text_of(result['messages'][-1])}")


if __name__ == "__main__":
    run("How many leave days does employee E101 have?", "t1")                 # safe: no approval
    run("Apply 3 days of leave for E101 for a family function.", "t2")      # risky: asks you
    run("Delete the employee record of E101.", "t3")                         # no such tool exists
