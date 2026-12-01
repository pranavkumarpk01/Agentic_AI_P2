from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from typing import TypedDict

llm = ChatGroq(
    model="llama-3.3-70b-versatile"
)

class SupportState(TypedDict):
    question: str
    answer: str

def generate_answer(state):
    response = llm.invoke(state["question"])

    return {
        "answer": response.content
    }

builder = StateGraph(SupportState)

builder.add_node("answer1", generate_answer)
builder.add_node("answer2", generate_llm)
builder.add_edge(START, "answer1")
builder.add_edge("answer1","answer2")
builder.add_edge("answer2", END)

app = builder.compile()

result = app.invoke({
    "question": "Explain the refund policy",
    "answer": ""
})

print(result["answer"])