# evaluation/02 - LLM-as-a-judge
# A second LLM call grades each answer against the reference answer (score 1-5).
# It understands meaning ("three days" == "3 days"), but costs money and can be wrong,
# so the judge prompt must be strict and the temperature must be 0.
# Run from the LangGraph folder:  python evaluation/02_llm_as_judge.py
import json
import pathlib
from pydantic import BaseModel, Field
from hr_bot import answer
from common import get_llm   # works because hr_bot.py adds ../ to the path

class Grade(BaseModel):
    score: int = Field(ge=1, le=5, description="5 = same meaning as reference, 1 = wrong or missing")
    reason: str = Field(description="One short sentence.")


judge = get_llm(temperature=0).with_structured_output(Grade)

JUDGE_PROMPT = """You are grading an HR chatbot.
Question: {question}
Reference answer (correct): {reference}
Chatbot answer: {answer}

Score 1-5 for CORRECTNESS only:
5 = same facts as the reference, 3 = partly correct or missing a detail, 1 = wrong or "I don't know".
Ignore style and length."""

dataset = json.loads((pathlib.Path(__file__).parent / "eval_dataset.json").read_text())["qa"]

scores = []
for case in dataset:
    bot = answer(case["question"])
    grade = judge.invoke(JUDGE_PROMPT.format(
        question=case["question"], reference=case["reference_answer"], answer=bot["answer"]))
    scores.append(grade.score)
    print(f"\n[{case['id']}] {case['question']}")
    print(f"   bot:   {bot['answer'][:100]}")
    print(f"   judge: {grade.score}/5 - {grade.reason}")

print("\n" + "-" * 60)
print(f"Average correctness: {sum(scores) / len(scores):.2f} / 5")
print(f"Answers scoring 4 or 5: {sum(s >= 4 for s in scores)}/{len(scores)}")
