# evaluation/hr_bot.py - the small system we are going to EVALUATE.
# It is a tiny HR helpdesk:
#   - answer():     a mini RAG bot (find policy text -> ask Gemini)
#   - pick_tools(): an agent that decides which tool to call
# This file is not run directly. The 0X_*.py files import it and test it.
import sys, pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

import re
from langchain_core.tools import tool
from common import get_llm, text_of

llm = get_llm(temperature=0)

POLICIES = {
    "leave_policy": "Employees get 12 casual leaves and 10 sick leaves per year. Up to 5 unused "
                    "sick leaves can be carried forward to the next year. Casual leaves cannot be carried forward.",
    "wfh_policy": "Employees can work from home 2 days per week with manager approval. "
                  "Interns must work from the office for their first month.",
    "reimbursement_policy": "Internet bills up to 1000 INR per month are reimbursed. Claims must be "
                            "submitted before the 5th of the next month with the bill attached.",
    "laptop_policy": "A lost or damaged laptop must be reported to IT within 24 hours. "
                     "A replacement laptop is issued within 3 working days.",
    "notice_period": "The notice period is 60 days for full-time employees and 15 days for interns.",
}

STOPWORDS = {"what", "is", "the", "a", "an", "i", "my", "can", "how", "for", "to", "of", "do",
             "on", "if", "will", "get", "in", "me", "many", "much", "are", "be", "it", "and"}


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS}


def retrieve(question: str, k: int = 2) -> list[str]:
    """Return the ids of the k best-matching policies (simple keyword overlap)."""
    scores = {doc_id: len(words(question) & words(text)) for doc_id, text in POLICIES.items()}
    ranked = sorted(scores, key=scores.get, reverse=True)
    return [doc_id for doc_id in ranked[:k] if scores[doc_id] > 0]


def answer(question: str) -> dict:
    sources = retrieve(question)
    context = "\n".join(POLICIES[s] for s in sources) or "No policy found."
    reply = llm.invoke(
        "Answer the employee's question using ONLY this policy text. "
        "If the answer is not in it, say you don't know. Max 2 sentences.\n"
        f"Policy text:\n{context}\n\nQuestion: {question}")
    return {"answer": text_of(reply), "sources": sources, "context": context}


# ---------------- tools for the agent ----------------
@tool
def search_policy(query: str) -> str:
    """Search company HR policies (leave rules, work from home, reimbursement, notice period)."""
    return answer(query)["answer"]


@tool
def check_leave_balance(employee_id: str) -> str:
    """Check the leave balance of an employee."""
    return f"{employee_id} has 8 leave days left."


@tool
def apply_leave(employee_id: str, days: int) -> str:
    """Apply leave for an employee for a number of days."""
    return f"Applied {days} days for {employee_id}."


@tool
def raise_it_ticket(issue: str) -> str:
    """Raise an IT support ticket for hardware, software or access problems."""
    return "Ticket IT-1042 created."


agent_llm = get_llm(temperature=0).bind_tools(
    [search_policy, check_leave_balance, apply_leave, raise_it_ticket])


def pick_tools(question: str) -> list[dict]:
    """Ask the agent what it WOULD do. Returns the tool calls without running them."""
    reply = agent_llm.invoke(question)
    return [{"name": c["name"], "args": c["args"]} for c in reply.tool_calls]
