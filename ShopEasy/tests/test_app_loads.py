"""Smoke test: the LangGraph agent can be built without calling Gemini.

WHY: catches broken imports or syntax errors before we build a Docker image.
No real API call is made, so no API key is needed.
"""


def test_agent_graph_builds():
    from app.graph import graph

    assert graph is not None
