# 08 - Retry mechanism
# If Gemini fails, or gives a bad answer, we try again (up to 3 times).
import time
from common import get_llm, show

llm = get_llm()

state = {"attempts": 0, "max_attempts": 3, "answer": "", "error": ""}
show("BEFORE", state)

while True:
    state["attempts"] += 1
    if state["attempts"] > 1:
        time.sleep(1)  # short pause before retrying

    try:
        text = llm.invoke("Pick a random whole number from 1 to 10. Reply with ONLY the number.").content.strip()
    except Exception as e:  # network / API problem
        state["error"] = f"API error: {e}"
    else:
        # A bad answer counts as a failure too
        if text.isdigit() and 1 <= int(text) <= 10:
            state["answer"] = text
            state["error"] = ""
        else:
            state["error"] = f"invalid output: '{text}'"
    show(f"AFTER attempt {state['attempts']}", state)

    if state["error"] == "":
        break  # success
    if state["attempts"] >= state["max_attempts"]:
        state["answer"] = f"Gave up after {state['attempts']} attempts"
        break
