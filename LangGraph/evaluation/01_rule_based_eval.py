# evaluation/01 - Rule-based evaluation (the simplest kind)
# Run every question from the test set through the bot and check the answer
# with plain Python rules: "does the answer contain the expected words?"
# Fast, free, repeatable, but it does not understand meaning.
# Run from the LangGraph folder:  python evaluation/01_rule_based_eval.py
import json
import pathlib
import time
from hr_bot import answer

dataset = json.loads((pathlib.Path(__file__).parent / "eval_dataset.json").read_text())["qa"]

passed = 0
print(f"{'id':<4} {'result':<6} {'secs':>5}  answer")
print("-" * 90)
for case in dataset:
    start = time.time()
    out = answer(case["question"])
    seconds = time.time() - start

    missing = [w for w in case["must_include"] if w.lower() not in out["answer"].lower()]
    ok = not missing
    passed += ok
    print(f"{case['id']:<4} {'PASS' if ok else 'FAIL':<6} {seconds:>5.1f}  {out['answer'][:70]}")
    if missing:
        print(f"{'':<17}missing: {missing}")

print("-" * 90)
print(f"Score: {passed}/{len(dataset)} passed ({100 * passed / len(dataset):.0f}%)")
print("\nRule checks are strict: '3 days' and 'three days' mean the same, but only one passes.")
