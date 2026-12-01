"""
01_chat_model.py  -  TOPIC 2: chat models and messages.

WHAT YOU LEARN
  1. A chat model takes a LIST of messages and returns ONE AI message.
  2. The system message sets the role, so tone changes without new code.
  3. The model is STATELESS: it only knows what is in the list you send.
  4. Temperature controls randomness.

RUN:  python 01_chat_model.py
"""
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from llm import get_model
from util import banner, step

model = get_model(temperature=0)

# ---------------------------------------------------------------------------
banner("PART 1: a list of messages in, one AI message out")
messages = [
    SystemMessage("You are a concise DevOps mentor."),
    HumanMessage("Explain a Docker layer in two sentences."),
]
reply = model.invoke(messages)

print("Type of the reply :", type(reply).__name__)    # AIMessage
print("Text              :", reply.text)
print("Token usage       :", reply.usage_metadata)    # cost control (real example 2)

# ---------------------------------------------------------------------------
banner("PART 2: change only the system message, the tone changes")
question = HumanMessage("Why should I write tests?")
for role in ["a strict bank compliance officer", "a friendly college senior"]:
    step(f"System message: You are {role}.")
    print(model.invoke([SystemMessage(f"You are {role}. Answer in two sentences."), question]).text)

# ---------------------------------------------------------------------------
banner("PART 3: the model is stateless")
step("Turn 1: we tell the model our name")
first = model.invoke([HumanMessage("My name is Pranav. Please remember it.")])
print(first.text)

step("Turn 2 WITHOUT history: only the new question is sent")
print(model.invoke([HumanMessage("What is my name?")]).text)

step("Turn 2 WITH history: we resend the earlier messages")
history = [HumanMessage("My name is Pranav. Please remember it."), first,
           HumanMessage("What is my name?")]
print(model.invoke(history).text)

# ---------------------------------------------------------------------------
banner("PART 4: temperature (0 = repeatable, higher = more varied)")
for t in (0, 1):
    step(f"temperature = {t}, asked twice")
    m = get_model(temperature=t)
    for _ in range(2):
        print("  ", m.invoke("Give me a name for a coffee shop. Reply with the name only.").text)

# ---------------------------------------------------------------------------
# BREAK IT ON PURPOSE (try these, then discuss):
#   - Send only a HumanMessage and no SystemMessage. What changes?
#   - Switch LLM_PROVIDER in .env and rerun. Which lines of THIS file changed?
#     (None. That is the point of topic 2.)
