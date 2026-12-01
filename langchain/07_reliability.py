"""
07_reliability.py  -  TOPIC 8: reliability and tracing.

WHAT YOU LEARN
  1. Retry: try the same call again for brief problems.
  2. Do NOT retry a bad request: it fails every time.
  3. Fallback: hand the request to a backup when the main one keeps failing.
  4. Tracing: see every step of every run.

Parts 1-3 simulate failures with ordinary functions, so you can watch the
behaviour without waiting for a real outage.

RUN:  python 07_reliability.py
"""
import os

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from llm import get_model
from util import banner, step

# ---------------------------------------------------------------------------
banner("PART 1: retry fixes brief problems (real example 1: month-end peak)")
attempts = {"count": 0}


def flaky_provider(question: str) -> str:
    attempts["count"] += 1
    print(f"  attempt {attempts['count']}")
    if attempts["count"] < 3:
        raise TimeoutError("provider is busy")       # fails twice, then works
    return f"answer to: {question}"


resilient = RunnableLambda(flaky_provider).with_retry(
    retry_if_exception_type=(TimeoutError,),          # only retry timeouts
    stop_after_attempt=4,
    wait_exponential_jitter=False,                    # no waiting, keeps the demo fast
)
print("  result:", resilient.invoke("What is a Pod?"))

# ---------------------------------------------------------------------------
banner("PART 2: a bad request is NOT retried")
bad_attempts = {"count": 0}


def bad_request(question: str) -> str:
    bad_attempts["count"] += 1
    raise ValueError("the input is malformed")


guarded = RunnableLambda(bad_request).with_retry(
    retry_if_exception_type=(TimeoutError,), stop_after_attempt=3, wait_exponential_jitter=False)
try:
    guarded.invoke("???")
except ValueError as error:
    print(f"  failed straight away after {bad_attempts['count']} attempt: {error}")

# ---------------------------------------------------------------------------
banner("PART 3: fallback to a backup (real example 2: overnight batch)")


def primary_down(question: str) -> str:
    raise ConnectionError("main provider is down")


backup_chain = (
    ChatPromptTemplate.from_template("Answer in one sentence: {question}")
    | get_model()
    | StrOutputParser()
)
primary = RunnableLambda(lambda d: primary_down(d["question"]))
safe = primary.with_fallbacks([backup_chain])         # primary fails -> backup runs
print("  reply from the backup:", safe.invoke({"question": "What is a Pod?"}))

# ---------------------------------------------------------------------------
banner("PART 4: retry and fallback together on a real chain")
real_chain = (
    ChatPromptTemplate.from_template("Answer in one sentence: {question}")
    | get_model()
    | StrOutputParser()
)
production_chain = real_chain.with_retry(stop_after_attempt=3).with_fallbacks([backup_chain])
print("  ", production_chain.invoke({"question": "Why do we use retries?"}))

# ---------------------------------------------------------------------------
banner("PART 5: tracing (real example 3: compliance review)")
if os.getenv("LANGSMITH_TRACING", "").lower() == "true" and os.getenv("LANGSMITH_API_KEY"):
    print("  Tracing is ON. Open https://smith.langchain.com and look at your latest runs.")
else:
    print("  Tracing is OFF. To turn it on, add these two lines to .env and rerun:")
    print("      LANGSMITH_TRACING=true")
    print("      LANGSMITH_API_KEY=<your key from smith.langchain.com>")
    print("  No code change is needed.")

# BREAK IT ON PURPOSE:
#   - Change retry_if_exception_type in PART 2 to (ValueError,). What happens
#     now, and why is that wasteful for a malformed request?
