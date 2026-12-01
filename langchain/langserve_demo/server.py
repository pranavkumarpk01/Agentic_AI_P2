"""
server.py  -  PART B: LangServe turns a chain into a REST API.

Read the README in this folder first: LangServe is DEPRECATED (since Nov 2024,
repository archived May 2026). We teach it as a bridge lesson because it shows,
in one line, that a Runnable can be served over HTTP.

The two chains are the same ones from lessons 04 and 05. Notice that NOTHING
about the chains changed. Only add_routes() is new.

RUN:   python server.py
THEN:  open http://localhost:8000/docs            (Swagger page, all routes)
       open http://localhost:8000/explain/playground/   (try it in the browser)
"""
import os
import sys

# Lets this file import llm.py and config.py from the parent folder.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langserve import add_routes

from llm import get_model

model = get_model()
parser = StrOutputParser()

# Chain 1: two input variables (topic, audience)
explain_chain = (
    ChatPromptTemplate.from_template("Explain {topic} to a {audience} in three sentences.")
    | model
    | parser
)

# Chain 2: one input variable (commits)
release_notes_chain = (
    ChatPromptTemplate.from_messages([
        ("system", "You write release notes for a software team. Use 3 short bullet points."),
        ("human", "Commit messages:\n{commits}"),
    ])
    | model
    | parser
)

app = FastAPI(title="LangServe class demo", version="1.0")

# THE one new line per chain: publish a Runnable as a set of HTTP routes.
add_routes(app, explain_chain, path="/explain")
add_routes(app, release_notes_chain, path="/release-notes")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
