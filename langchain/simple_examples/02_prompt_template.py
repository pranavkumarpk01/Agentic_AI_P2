# 02 - Prompt template
# A template has placeholders like {topic}. We fill them in from our state.
from langchain_core.prompts import ChatPromptTemplate
from common import get_llm, show

llm = get_llm()

prompt_template = ChatPromptTemplate.from_messages([
    ("system", "You are a teacher who explains things in a {style} style."),
    ("human", "Explain {topic} in 3 short bullet points."),
])

state = {"topic": "LangChain prompt templates", "style": "simple", "prompt": "", "answer": ""}
show("BEFORE", state)

# Step 1: fill the placeholders
messages = prompt_template.invoke({"topic": state["topic"], "style": state["style"]}).to_messages()
state["prompt"] = "\n".join(f"[{m.type}] {m.content}" for m in messages)
show("AFTER filling the template", state)

# Step 2: send the filled messages to Gemini
state["answer"] = llm.invoke(messages).content
show("AFTER calling the LLM", state)
