# LangServe demo (Part B of the course)

## Status: deprecated, taught as a bridge lesson

- The LangServe repository says the project has been **deprecated since Nov 18, 2024**
  and was **archived on May 5, 2026** (read-only). Only community bug fixes were accepted.
- LangChain recommends **LangGraph Platform**, which was renamed **LangSmith Deployment**
  in October 2025, for new projects.
- We still teach it because it shows in one line that a Runnable can be served over HTTP,
  and because students will meet it in existing code.
- For a new project use plain FastAPI (you write the routes) or the LangGraph server.

Links: https://github.com/langchain-ai/langserve ,
https://github.com/langchain-ai/langserve/issues/791 ,
https://www.langchain.com/langsmith/deployment

## What it adds to a chain

`add_routes(app, chain, path="/explain")` publishes the chain as HTTP routes:

| Runnable method (lesson 05) | LangServe route | Method |
| --- | --- | --- |
| `chain.invoke` | `/explain/invoke` | POST |
| `chain.batch` | `/explain/batch` | POST |
| `chain.stream` | `/explain/stream` (Server-Sent Events) | POST |
| intermediate steps | `/explain/stream_log`, `/explain/stream_events` | POST |
| input / output / config schema | `/explain/input_schema`, `/output_schema`, `/config_schema` | GET |
| try it in a browser | `/explain/playground/` | GET |
| all routes (Swagger) | `/docs` | GET |

## Run it

```bash
# from the langchain folder, with your venv active
pip install -r langserve_demo/requirements-langserve.txt

cd langserve_demo
python server.py            # terminal 1
python client.py            # terminal 2
```

No API key handy? Run both terminals with `LLM_PROVIDER=fake` to see every route working
with canned replies:

```bash
LLM_PROVIDER=fake python server.py
```

## Try it with curl

The request body always wraps the chain input in an `input` key (`inputs` for batch):

```bash
curl -X POST localhost:8000/explain/invoke \
  -H 'content-type: application/json' \
  -d '{"input": {"topic": "a load balancer", "audience": "student"}}'

curl -X POST localhost:8000/explain/batch \
  -H 'content-type: application/json' \
  -d '{"inputs": [{"topic": "a Pod", "audience": "manager"}, {"topic": "a Docker image", "audience": "manager"}]}'

curl -N -X POST localhost:8000/explain/stream \
  -H 'content-type: application/json' \
  -d '{"input": {"topic": "a load balancer", "audience": "student"}}'

curl localhost:8000/explain/input_schema
```

Send a wrong body such as `{"input": {"subject": "cats"}}` and show the validation error:
that is the input schema from lesson 04 being enforced.

## Tested with

`langserve` 0.3.3, `langchain` 1.4.7, `langchain-core` 1.7.3, `fastapi` 0.162.0,
`pydantic` 2.13.5 (Oct 30, 2026), using the `fake` provider. Because the project is
archived, pin versions and do not expect compatibility with future LangChain releases.

## Exercises

1. Add a third chain from lesson 06 and publish it under its own path.
2. Open `/explain/playground/` and call the chain without writing any code.
3. Write the same two routes by hand in plain FastAPI (about 30 lines) and compare.
4. Add FastAPI middleware that rejects requests without an `x-api-key` header.
