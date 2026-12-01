# 01 - LLM calling
# The simplest LangChain code: send a question to Gemini and get an answer back.
from common import get_llm, show

llm = get_llm()

# "state" is just a dictionary we keep updating while the code runs
state = {"question": "What is LangChain in one sentence?", "answer": ""}
show("BEFORE", state)

response = llm.invoke(state["question"])   # the call to Gemini
state["answer"] = response.content

show("AFTER", state)
