# 10 - Planning agent vs Reactive agent
# Same task, same tools, two different ways of thinking.
#
#   REACTIVE (ReAct):  think -> act -> look at result -> think again ...
#                      The agent decides only the NEXT step each time.
#   PLANNING (Plan-and-Execute): first write the full plan, then run the
#                      steps one by one, then write the final answer.
#
# Run both:          python 10_planning_vs_reactive.py
# Run only one:      python 10_planning_vs_reactive.py reactive
#                    python 10_planning_vs_reactive.py planner
import operator
import sys
from typing import Annotated, TypedDict
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from common import get_llm, text_of


# ---------------- Tools (same for both agents) ----------------
@tool
def get_weather(city: str) -> str:
    """Get the weather forecast for a city (demo data)."""
    data = {"goa": "32 C and sunny", "coorg": "22 C with light rain", "manali": "8 C with snow"}
    return data.get(city.lower(), "25 C and clear")


@tool
def get_hotel_price(city: str) -> int:
    """Get the hotel price in INR per person per night for a city (demo data)."""
    return {"goa": 3500, "coorg": 4200, "manali": 2800}.get(city.lower(), 3000)


@tool
def calculate(expression: str) -> str:
    """Calculate a simple math expression, for example '3500 * 10 * 2'."""
    if not set(expression) <= set("0123456789+-*/(). "):
        return "Error: only numbers and + - * / ( ) are allowed"
    return str(eval(expression, {"__builtins__": {}}))


tools = [get_weather, get_hotel_price, calculate]
tools_by_name = {t.name: t for t in tools}
llm = get_llm(temperature=0)
llm_with_tools = llm.bind_tools(tools)

TASK = (
    "We are planning a 2-night team offsite for 10 people. Compare Goa and Coorg: "
    "check the weather and the hotel price in both, calculate the total hotel cost "
    "for each city, and recommend one."
)


# =================== 1) REACTIVE AGENT (ReAct loop) ===================
class ReactiveState(TypedDict):
    messages: Annotated[list, add_messages]


def reactive_agent(state: ReactiveState) -> dict:
    # The LLM sees everything so far and decides ONLY the next action.
    return {"messages": [llm_with_tools.invoke(state["messages"])]}


r = StateGraph(ReactiveState)
r.add_node("agent", reactive_agent)
r.add_node("tools", ToolNode(tools))
r.add_edge(START, "agent")
r.add_conditional_edges("agent", tools_condition)  # tool requested? -> tools, else END
r.add_edge("tools", "agent")
reactive_graph = r.compile()


# =================== 2) PLANNING AGENT (Plan -> Execute -> Answer) ===================
class Plan(BaseModel):
    steps: list[str] = Field(description="Short, ordered steps. Each step does exactly one thing.")


class PlannerState(TypedDict):
    task: str
    plan: list[str]
    current: int                                   # index of the step to run next
    results: Annotated[list[str], operator.add]    # each step appends its result
    answer: str


def planner(state: PlannerState) -> dict:
    # ONE LLM call writes the whole plan before anything is executed.
    prompt = (
        f"Break this task into small steps.\nTask: {state['task']}\n"
        f"Available tools: {', '.join(tools_by_name)}.\n"
        "Do not answer the task. Only list the steps."
    )
    plan = llm.with_structured_output(Plan).invoke(prompt)
    return {"plan": plan.steps, "current": 0}


def executor(state: PlannerState) -> dict:
    # Runs exactly ONE step of the plan. It can use a tool for that step.
    step = state["plan"][state["current"]]
    reply = llm_with_tools.invoke([
        SystemMessage("Do only this one step. Use a tool if it helps. Be brief."),
        HumanMessage(f"Step: {step}\nResults of earlier steps: {state['results']}"),
    ])
    if reply.tool_calls:
        outputs = [str(tools_by_name[c["name"]].invoke(c["args"])) for c in reply.tool_calls]
        result = f"{step} -> {'; '.join(outputs)}"
    else:
        result = f"{step} -> {text_of(reply)}"
    return {"results": [result], "current": state["current"] + 1}


def more_steps_left(state: PlannerState) -> str:
    return "executor" if state["current"] < len(state["plan"]) else "final_answer"


def final_answer(state: PlannerState) -> dict:
    notes = "\n".join(state["results"])
    reply = llm.invoke(f"Task: {state['task']}\nStep results:\n{notes}\nWrite a short final answer.")
    return {"answer": text_of(reply)}


p = StateGraph(PlannerState)
p.add_node("planner", planner)
p.add_node("executor", executor)
p.add_node("final_answer", final_answer)
p.add_edge(START, "planner")
p.add_edge("planner", "executor")
p.add_conditional_edges("executor", more_steps_left, ["executor", "final_answer"])
p.add_edge("final_answer", END)
planner_graph = p.compile()

graph = planner_graph  # lets render_graph.py draw the planner graph


# ---------------- Run and compare ----------------
def run_reactive() -> int:
    print("\n" + "#" * 60 + "\n# REACTIVE AGENT: decides one step at a time\n" + "#" * 60)
    llm_calls = 0
    for state in reactive_graph.stream({"messages": [HumanMessage(TASK)]}, stream_mode="values"):
        last = state["messages"][-1]
        if last.type == "ai":
            llm_calls += 1
            if last.tool_calls:
                print(f"\n[think #{llm_calls}] next action ->",
                      ", ".join(f"{c['name']}({c['args']})" for c in last.tool_calls))
            else:
                print(f"\n[think #{llm_calls}] FINAL ANSWER:\n{text_of(last)}")
        elif last.type == "tool":
            print(f"   [observe] {last.name} returned: {last.content}")
    return llm_calls


def run_planner() -> int:
    print("\n" + "#" * 60 + "\n# PLANNING AGENT: plan first, then execute\n" + "#" * 60)
    start = {"task": TASK, "plan": [], "current": 0, "results": [], "answer": ""}
    plan_length = 0
    for update in planner_graph.stream(start, stream_mode="updates"):
        for node, change in update.items():
            if node == "planner":
                plan_length = len(change["plan"])
                print("\n[PLAN]")
                for i, s in enumerate(change["plan"], 1):
                    print(f"   {i}. {s}")
            elif node == "executor":
                print(f"\n[EXECUTE step {change['current']}] {change['results'][0]}")
            elif node == "final_answer":
                print(f"\n[FINAL ANSWER]\n{change['answer']}")
    return 1 + plan_length + 1   # plan + one per step + final answer


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "both"
    if mode in ("reactive", "both"):
        print(f"\nReactive agent used {run_reactive()} LLM calls.")
    if mode in ("planner", "both"):
        print(f"\nPlanning agent used {run_planner()} LLM calls.")
