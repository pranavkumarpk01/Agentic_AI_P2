"""
15_code_debugger_agent.py  -  STRETCH PROJECT: a self-correcting code debugger.

The loop (topic 11, in a different costume):
    RUN the code -> OBSERVE the error or wrong output -> ask the model to FIX it
    -> RUN again ... and stop after MAX_TRIES attempts.

The starting program has two bugs on purpose:
  bug 1: a typo in a function name    (crashes with NameError)
  bug 2: a wrong index in the formula (does NOT crash, but prints wrong numbers)
Bug 2 shows why the loop checks the OUTPUT, not only for crashes.

SAFETY: this runs code written by a model on YOUR computer. It runs in a
temporary folder with a 10-second time limit, and it asks before every run.
Only use it with small, simple programs like this one.

RUN:  python 15_code_debugger_agent.py          (asks before each run)
      python 15_code_debugger_agent.py --yes    (skips the question, for a class demo)
NOTE: needs a real model.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from llm import get_model
from util import banner

MAX_TRIES = 4
AUTO_YES = "--yes" in sys.argv

TASK = "Print the first 10 Fibonacci numbers (0, 1, 1, 2, ...), one number per line."
EXPECTED_OUTPUT = "\n".join(["0", "1", "1", "2", "3", "5", "8", "13", "21", "34"])

BUGGY_CODE = '''\
def fibonacci(n):
    numbers = [0, 1]
    for i in range(2, n):
        numbers.append(numbers[i - 1] + numbers[i - 3])
    return numbers

for value in fibnacci(10):
    print(value)
'''


def extract_code(text: str) -> str:
    """Models often wrap code in ```python fences. Keep only the code."""
    match = re.search(r"```(?:python)?\n(.*?)```", text, re.DOTALL)
    return (match.group(1) if match else text).strip() + "\n"


# The FIX step is an LCEL chain: prompt | model | parser | clean-up function.
fixer = (
    ChatPromptTemplate.from_template(
        "Task: {task}\n\nThis Python program does not work yet.\n\nCODE:\n{code}\n\n"
        "WHAT HAPPENED WHEN IT RAN:\n{feedback}\n\n"
        "Fix the program. Reply with the complete corrected program only, in one ```python block.")
    | get_model()
    | StrOutputParser()
    | RunnableLambda(extract_code)
)


def run_code(code: str) -> tuple[bool, str]:
    """Run the code in a temporary folder. Returns (matches_expected, feedback)."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "attempt.py"
        path.write_text(code)
        try:
            done = subprocess.run([sys.executable, str(path)], capture_output=True,
                                  text=True, timeout=10, cwd=folder)
        except subprocess.TimeoutExpired:
            return False, "The program ran longer than 10 seconds and was stopped."

    if done.returncode != 0:
        return False, f"The program crashed.\nError output:\n{done.stderr.strip()[-600:]}"
    if done.stdout.strip() != EXPECTED_OUTPUT:
        return False, (f"The program ran without errors but printed the wrong output.\n"
                       f"It printed:\n{done.stdout.strip()}\nExpected:\n{EXPECTED_OUTPUT}")
    return True, "Output is correct."


banner("Starting code (two bugs)")
code = BUGGY_CODE
print(code)

for attempt in range(1, MAX_TRIES + 1):
    banner(f"Attempt {attempt} of {MAX_TRIES}")
    if not AUTO_YES and input("Run this code on your computer? [y/N] ").strip().lower() != "y":
        print("Stopped by you.")
        break

    ok, feedback = run_code(code)                      # ACT + OBSERVE
    print(feedback)
    if ok:
        banner("SUCCESS: final program")
        print(code)
        break

    print("\nAsking the model to fix it...")             # REASON
    code = fixer.invoke({"task": TASK, "code": code, "feedback": feedback})
    print(code)
else:
    print(f"\nGave up after {MAX_TRIES} attempts. Read the last feedback and fix it by hand.")

# TRY IT:
#   - Set MAX_TRIES = 1. What does the stop rule do?
#   - Change TASK and EXPECTED_OUTPUT to a different small program.
