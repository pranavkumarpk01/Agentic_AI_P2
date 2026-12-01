# ShopEasy Support Agent – project rules
## What this is
A teaching project: a LangGraph customer-support agent for an online store.
Customers check orders, ask policy questions, and request refunds.
Refunds < 1000 INR are automatic; >= 1000 INR need manager approval (HITL).
## Stack
Python 3.12, LangGraph, langchain-google-genai (Gemini), SQLite, python-dotenv.
Model name and API key come from .env via app/config.py. Never hardcode keys.
## Design rules (do not break)
- The LLM interprets; code enforces. Ownership, eligibility, amounts and the
1000 INR threshold are plain Python, never decided by the LLM.
- customer
id comes from the session (CLI argument), never from chat text.
_
- Refund amount is always read from the orders table, never from the message.
- Three separate SQLite files in data/: shop.db, checkpoints.db, memory.db.
- Every refund decision writes an audit
log row.
_
## Code style
- Beginner-friendly: short functions, type hints, a docstring and comments
explaining WHY on every node and tool. This code is shown in class.
- No classes unless needed. No extra frameworks.
- Build ONLY the phase requested. Do not add features from later phases.
## How to run
source .venv/bin/activate
python -m app.db python cli
customer.py --customer C001
_
python cli
manager.py
_
python eval/run
eval.py