# evaluation/03 - Evaluating a RAG system in two separate parts
#   PART 1 Retrieval:  did we FIND the right document?      (no LLM needed)
#       Hit rate @k  = % of questions where the right doc is in the top k results
#       MRR          = 1 / position of the right doc (1st -> 1.0, 2nd -> 0.5, missing -> 0)
#   PART 2 Generation: is the answer FAITHFUL to the retrieved text? (LLM judge)
#       Faithful = every claim in the answer is supported by the context (no hallucination)
# Run from the LangGraph folder:  python evaluation/03_rag_eval.py
import json
import pathlib
from typing import Literal
from pydantic import BaseModel, Field
from hr_bot import answer, retrieve
from common import get_llm

dataset = json.loads((pathlib.Path(__file__).parent / "eval_dataset.json").read_text())["qa"]

# ---------------- PART 1: retrieval ----------------
print("PART 1: RETRIEVAL\n")
hits, reciprocal_ranks = 0, []
for case in dataset:
    found = retrieve(case["question"], k=2)
    rank = found.index(case["relevant_doc"]) + 1 if case["relevant_doc"] in found else 0
    hits += rank > 0
    reciprocal_ranks.append(1 / rank if rank else 0)
    print(f"[{case['id']}] expected={case['relevant_doc']:<21} got={found}  "
          f"{'HIT at ' + str(rank) if rank else 'MISS'}")

print(f"\nHit rate @2: {hits}/{len(dataset)} = {100 * hits / len(dataset):.0f}%")
print(f"MRR:         {sum(reciprocal_ranks) / len(dataset):.2f}")
print("A MISS here means the LLM never saw the right text, so the answer CAN'T be right.")


# ---------------- PART 2: faithfulness ----------------
class Faithfulness(BaseModel):
    verdict: Literal["faithful", "not_faithful"]
    reason: str = Field(description="One short sentence.")


judge = get_llm(temperature=0).with_structured_output(Faithfulness)

print("\n\nPART 2: FAITHFULNESS (is every claim backed by the retrieved text?)\n")
faithful = 0
for case in dataset:
    bot = answer(case["question"])
    v = judge.invoke(
        "Check whether the ANSWER only states things that are supported by the CONTEXT. "
        "Saying 'I don't know' is faithful.\n"
        f"CONTEXT:\n{bot['context']}\n\nANSWER:\n{bot['answer']}")
    faithful += v.verdict == "faithful"
    print(f"[{case['id']}] {v.verdict:<13} {v.reason}")

print(f"\nFaithfulness: {faithful}/{len(dataset)} = {100 * faithful / len(dataset):.0f}%")
