"""
05_runnable_protocol.py  -  TOPIC 6: the Runnable protocol.

WHAT YOU LEARN
  Every block (prompt, model, parser, whole chain) can be called the same
  three ways, plus async versions:
      invoke  -> one input, one output
      batch   -> many inputs, run together
      stream  -> output in pieces as it is produced

RUN:  python 05_runnable_protocol.py
"""
import asyncio
import time

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from llm import get_model
from util import banner, step

chain = (
    ChatPromptTemplate.from_template("Answer in one short sentence: {question}")
    | get_model()
    | StrOutputParser()
)
questions = [
    "What is a Kubernetes Pod?", "What is a Docker image?", "What is Terraform state?",
    "What is a CI pipeline?", "What is a load balancer?",
]
inputs = [{"question": q} for q in questions]

# ---------------------------------------------------------------------------
banner("PART 1: invoke (one input, one output)")
print(chain.invoke(inputs[0]))

# ---------------------------------------------------------------------------
banner("PART 2: batch vs a loop (real example 2: overnight ticket job)")
step("A plain loop, one at a time")
start = time.time()
for item in inputs:
    chain.invoke(item)
loop_seconds = time.time() - start
print(f"  {loop_seconds:.2f} seconds")

step("batch: all five together")
start = time.time()
results = chain.batch(inputs, config={"max_concurrency": 5})
batch_seconds = time.time() - start
print(f"  {batch_seconds:.2f} seconds, {len(results)} results")
print("  (With a real model, batch is usually much faster than the loop.)")

# ---------------------------------------------------------------------------
banner("PART 3: stream (real example 3: live chat)")
print("  ", end="")
for piece in chain.stream({"question": "Explain what a load balancer does."}):
    print(piece, end="", flush=True)    # words appear as they are produced
print()

# ---------------------------------------------------------------------------
banner("PART 4: async, many users at once")


async def main():
    step("astream: the async version of stream")
    print("  ", end="")
    async for piece in chain.astream({"question": "What is a Pod?"}):
        print(piece, end="", flush=True)
    print()

    step("ainvoke + gather: three users served concurrently")
    answers = await asyncio.gather(*(chain.ainvoke(item) for item in inputs[:3]))
    for answer in answers:
        print("  -", answer[:80])


asyncio.run(main())

# ---------------------------------------------------------------------------
banner("PART 5: every Runnable can describe its input and output")
print("input :", chain.input_schema.model_json_schema()["properties"])
print("output:", chain.output_schema.model_json_schema())

# ---------------------------------------------------------------------------
banner("PART 6: intermediate events (how UIs show 'searching...')")


async def show_events():
    async for event in chain.astream_events({"question": "What is a Pod?"}, version="v2"):
        if event["event"].endswith("_start"):
            print(f"  started: {event['name']}")


asyncio.run(show_events())

# BREAK IT ON PURPOSE:
#   - Which call style would a web page use to show words as they are written?
#   - Add a 6th question to the batch. Is the time growing by 1/5 or barely?
