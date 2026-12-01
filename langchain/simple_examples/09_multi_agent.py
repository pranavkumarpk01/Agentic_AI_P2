# 09 - Multi-agent system (simple manager loop)
# A "manager" decides which helper to call next: researcher or writer.
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from common import get_llm, show

llm = get_llm()
parser = StrOutputParser()

researcher_chain = ChatPromptTemplate.from_template(
    "You are a researcher. Give 3 short key facts about: {task}") | llm | parser
writer_chain = ChatPromptTemplate.from_template(
    "You are a writer. Using these facts, write a 4-sentence blog intro.\nFacts:\n{research}"
) | llm | parser

supervisor_prompt = ChatPromptTemplate.from_template(
    "You manage two helpers: researcher and writer.\n"
    "Task: {task}\n"
    "Research done: {research_done}\n"
    "Article done: {article_done}\n"
    "Research must come before writing. When the article is done, answer finish.\n"
    "Reply with exactly one word: researcher, writer or finish."
)


def supervisor_decide(state: dict) -> str:
    text = (supervisor_prompt | llm | parser).invoke({
        "task": state["task"],
        "research_done": "yes" if state["research"] else "no",
        "article_done": "yes" if state["article"] else "no",
    }).lower()
    # Fallback rule if the reply is unclear
    default = "researcher" if not state["research"] else ("writer" if not state["article"] else "finish")
    return next((c for c in ["researcher", "writer", "finish"] if c in text), default)


state = {"task": "why LangChain is useful for AI apps", "research": "", "article": "", "steps": 0}
show("BEFORE", state)

while True:
    state["steps"] += 1
    if state["steps"] > 6:   # safety stop so the loop always ends
        break

    choice = supervisor_decide(state)
    print(f"\nSupervisor chose: {choice}")
    if choice == "finish":
        break
    if choice == "researcher":
        state["research"] = researcher_chain.invoke({"task": state["task"]})
    else:
        state["article"] = writer_chain.invoke({"research": state["research"]})
    show(f"AFTER {choice}", state)
