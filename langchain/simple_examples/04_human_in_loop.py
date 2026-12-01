# 04 - Human in the loop
# The program shows a draft and waits for YOU to approve it or give feedback.
from common import get_llm, show

llm = get_llm()

state = {"task": "a coffee shop mobile app", "draft": "", "feedback": "",
         "approved": False, "final": ""}
show("BEFORE", state)

while not state["approved"]:
    request = f"Write a 2-line catchy tagline for: {state['task']}."
    if state["feedback"]:
        request += f" Improve it using this feedback: {state['feedback']}"
    state["draft"] = llm.invoke(request).content
    show("DRAFT created", state)

    answer = input("\nType 'yes' to approve, or type your feedback: ").strip()
    if answer.lower() == "yes":
        state["approved"] = True
    else:
        state["feedback"] = answer

state["final"] = state["draft"]
show("AFTER (approved)", state)
