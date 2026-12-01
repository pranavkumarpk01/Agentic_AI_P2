"""
04_lcel_chains.py  -  TOPIC 5: chains and LCEL (the pipe).

WHAT YOU LEARN
  1. prompt | model | parser reads left to right: each output feeds the next.
  2. Open the pipe: run each stage alone and see the TYPE that flows.
  3. A finished chain is itself a block, so chains nest.
  4. A chain knows the shape of its own input.

RUN:  python 04_lcel_chains.py
"""
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from llm import get_model
from util import banner, step

model = get_model()
parser = StrOutputParser()

prompt = ChatPromptTemplate.from_messages([
    ("system", "You write release notes for a software team. Use 3 short bullet points."),
    ("human", "Commit messages:\n{commits}"),
])
commits = "fix: retry failed payments\nfeat: add dark mode\nchore: bump dependencies"

# ---------------------------------------------------------------------------
banner("PART 1: the pipe (real example 1: release-notes writer)")
chain = prompt | model | parser          # <- this one line IS the chain
print(chain.invoke({"commits": commits}))

# ---------------------------------------------------------------------------
banner("PART 2: open the pipe, run each stage alone")
step("Stage 1: the prompt turns a dict into messages")
prompt_value = prompt.invoke({"commits": commits})
print("  type:", type(prompt_value).__name__)

step("Stage 2: the model turns messages into an AI message")
ai_message = model.invoke(prompt_value)
print("  type:", type(ai_message).__name__)

step("Stage 3: the parser turns the AI message into a string")
text = parser.invoke(ai_message)
print("  is it a plain string?", isinstance(text, str))

# ---------------------------------------------------------------------------
banner("PART 3: chains nest (real example 2: translation pipeline)")
translate = (
    ChatPromptTemplate.from_template(
        "Translate this into Kannada. Output only the translation.\n\n{text}")
    | model
    | parser
)
# {"text": chain} runs the first chain and hands its output to {text}.
release_notes_in_kannada = {"text": chain} | translate
print(release_notes_in_kannada.invoke({"commits": commits}))

# ---------------------------------------------------------------------------
banner("PART 4: another chain (real example 3: code explainer)")
explain_code = (
    ChatPromptTemplate.from_template(
        "Explain this code to a {level} in plain English, in 3 sentences.\n\n{code}")
    | model
    | parser
)
print(explain_code.invoke({"level": "first-year student", "code": "print(sum(x * x for x in range(5)))"}))

# ---------------------------------------------------------------------------
banner("PART 5: a chain knows its own input shape")
print("release-notes chain needs :", list(chain.input_schema.model_json_schema()["properties"]))
print("code-explainer chain needs:", list(explain_code.input_schema.model_json_schema()["properties"]))
print("(LangServe publishes exactly this later, in the langserve_demo folder.)")

# BREAK IT ON PURPOSE:
#   - Call chain.invoke("just a string") instead of a dict. Read the error.
#   - Remove the parser from the chain. What type do you get back now?
