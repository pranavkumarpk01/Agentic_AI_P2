# 07 - Conditional execution
# Look at the result, then choose which chain runs next with a normal if/else.
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from common import get_llm, show

llm = get_llm()
parser = StrOutputParser()

classify_chain = ChatPromptTemplate.from_template(
    "Classify this question as exactly one word: math, creative or general.\n"
    "Question: {question}\nAnswer with only that one word."
) | llm | parser
math_chain = ChatPromptTemplate.from_template(
    "Solve this step by step, then give a short answer: {question}") | llm | parser
creative_chain = ChatPromptTemplate.from_template(
    "Answer creatively in 3 lines: {question}") | llm | parser
general_chain = ChatPromptTemplate.from_template(
    "Answer briefly: {question}") | llm | parser

state = {"question": "What is 15% of 240?", "category": "", "answer": ""}
show("BEFORE", state)

# Step 1: classify the question
text = classify_chain.invoke({"question": state["question"]}).lower()
state["category"] = next((c for c in ["math", "creative", "general"] if c in text), "general")
show("AFTER classify", state)

# Step 2: the condition decides which chain runs
if state["category"] == "math":
    state["answer"] = math_chain.invoke({"question": state["question"]})
elif state["category"] == "creative":
    state["answer"] = creative_chain.invoke({"question": state["question"]})
else:
    state["answer"] = general_chain.invoke({"question": state["question"]})
show("AFTER answer", state)
