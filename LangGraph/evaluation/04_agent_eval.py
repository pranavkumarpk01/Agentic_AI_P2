# evaluation/04 - Evaluating an AGENT: did it choose the right tool with the right arguments?
# For agents the final text is not enough. We also check the ACTIONS:
#   Tool accuracy     = % of cases where the agent picked the expected tool
#   Argument accuracy = % of cases where the important arguments are correct
# Run from the LangGraph folder:  python evaluation/04_agent_eval.py
import json
import pathlib
from hr_bot import pick_tools

cases = json.loads((pathlib.Path(__file__).parent / "eval_dataset.json").read_text())["tool_cases"]

tool_ok, args_ok = 0, 0
print(f"{'id':<4} {'expected':<20} {'agent chose':<20} tool  args")
print("-" * 70)
for case in cases:
    calls = pick_tools(case["question"])
    chosen = calls[0] if calls else {"name": "(no tool)", "args": {}}

    right_tool = chosen["name"] == case["expected_tool"]
    # Only compare the arguments we care about (for example the employee id)
    # (.removesuffix(".0") because some models send the number 2 as 2.0)
    right_args = right_tool and all(
        str(chosen["args"].get(k)).removesuffix(".0") == str(v) for k, v in case["expected_args"].items())

    tool_ok += right_tool
    args_ok += right_args
    print(f"{case['id']:<4} {case['expected_tool']:<20} {chosen['name']:<20} "
          f"{'OK' if right_tool else 'XX':<5} {'OK' if right_args else 'XX'}")
    if right_tool and not right_args:
        print(f"{'':<5}args were: {chosen['args']}  expected: {case['expected_args']}")

print("-" * 70)
print(f"Tool accuracy:     {tool_ok}/{len(cases)} = {100 * tool_ok / len(cases):.0f}%")
print(f"Argument accuracy: {args_ok}/{len(cases)} = {100 * args_ok / len(cases):.0f}%")
