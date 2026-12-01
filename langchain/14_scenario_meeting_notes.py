"""
14_scenario_meeting_notes.py  -  SCENARIO 3: meeting notes to action items and an email.

Blocks used (numbers are the topics):
  prompt templates (3) + structured output (4) + parallel chains (7)
  + streaming (6)

RUN:  python 14_scenario_meeting_notes.py
NOTE: needs a real model (structured output).
"""
from operator import itemgetter

from pydantic import BaseModel, Field
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnableParallel

from llm import get_model
from util import banner

model = get_model()
parser = StrOutputParser()


# --- (4) action items come back as typed objects --------------------------------
class ActionItem(BaseModel):
    owner: str = Field(description="Person responsible")
    task: str = Field(description="What they must do")
    due: str = Field(description="Due date or day, or 'not stated'")


class ActionList(BaseModel):
    items: list[ActionItem]


# --- (7) three chains read the SAME transcript at the same time -----------------
analysis = RunnableParallel(
    summary=ChatPromptTemplate.from_template(
        "Summarise this meeting in two sentences.\n\n{transcript}") | model | parser,
    actions=ChatPromptTemplate.from_template(
        "List every action item.\n\n{transcript}") | model.with_structured_output(ActionList),
    decisions=ChatPromptTemplate.from_template(
        "List the decisions made, one per line.\n\n{transcript}") | model | parser,
    tone=itemgetter("tone"),                        # carry the requested tone forward
)


def prepare_email_inputs(data: dict) -> dict:
    lines = [f"- {i.owner}: {i.task} (due {i.due})" for i in data["actions"].items]
    return {**data, "actions": "\n".join(lines)}


# --- (3) a prompt template turns the combined result into an email ---------------
email_chain = (
    ChatPromptTemplate.from_template(
        "Write a {tone} follow-up email to the team.\n\n"
        "Summary: {summary}\n\nAction items:\n{actions}\n\nDecisions:\n{decisions}")
    | model
    | parser
)

full_pipeline = analysis | RunnableLambda(prepare_email_inputs) | email_chain

transcript = (
    "Asha: Let us ship the beta on Friday. Ravi: I will fix the login bug by Wednesday. "
    "Meena: I will update the user docs before the release. Asha: Decision, we retire the old "
    "dashboard. Ravi: Agreed. Asha: Meena, please also email the beta testers on Thursday."
)

banner("Step 1: the three parallel analyses (typed action items)")
analysed = analysis.invoke({"transcript": transcript, "tone": "friendly"})
print("Summary  :", analysed["summary"])
print("Decisions:", analysed["decisions"])
print("Actions  :")
for item in analysed["actions"].items:
    print(f"   - {item.owner}: {item.task} (due {item.due})")

banner("Step 2: the email, streamed word by word (6)")
for piece in full_pipeline.stream({"transcript": transcript, "tone": "friendly"}):
    print(piece, end="", flush=True)
print()

# TRY IT:
#   - Change "friendly" to "formal". Which lines of code changed? (None.)
#   - Add a fourth parallel chain, "risks". Where does it plug in?
