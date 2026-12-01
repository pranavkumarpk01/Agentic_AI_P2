# 05 - Parallel execution
# Three chains run at the same time. RunnableParallel runs them together.
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableParallel
from common import get_llm, show

llm = get_llm()
parser = StrOutputParser()  # keeps only the text of the answer

pros_chain = ChatPromptTemplate.from_template(
    "List the advantages of {topic}. Use 2 short sentences.") | llm | parser
cons_chain = ChatPromptTemplate.from_template(
    "List the disadvantages of {topic}. Use 2 short sentences.") | llm | parser
examples_chain = ChatPromptTemplate.from_template(
    "Give real-world examples of {topic}. Use 2 short sentences.") | llm | parser

# All three chains get the same input and run AT THE SAME TIME
parallel = RunnableParallel(pros=pros_chain, cons=cons_chain, examples=examples_chain)

summary_chain = ChatPromptTemplate.from_template(
    "Combine these notes into a short summary:\nPros: {pros}\nCons: {cons}\nExamples: {examples}"
) | llm | parser

state = {"topic": "using AI agents in customer support"}
show("BEFORE", state)

# Step 1: the parallel step
state.update(parallel.invoke(state))
show("AFTER parallel step", state)

# Step 2: combine the three results
state["summary"] = summary_chain.invoke({
    "pros": state["pros"], "cons": state["cons"], "examples": state["examples"],
})
show("AFTER combining", state)
