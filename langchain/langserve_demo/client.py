"""
client.py  -  call the LangServe server from Python.

RemoteRunnable makes a remote chain look like a LOCAL Runnable, so everything
from lesson 05 (invoke, batch, stream) works unchanged, and it can even sit
inside a local chain.

RUN (with server.py already running in another terminal):  python client.py
"""
import httpx
from langchain_core.runnables import RunnableLambda
from langserve import RemoteRunnable

# NOTE the trailing slash on the URL.
explain = RemoteRunnable("http://localhost:8000/explain/")

print("=" * 70)
print("1. invoke: one input, one output")
print(explain.invoke({"topic": "a load balancer", "audience": "first-year student"}))

print("\n" + "=" * 70)
print("2. batch: several inputs at once")
for answer in explain.batch([
    {"topic": "a Pod", "audience": "manager"},
    {"topic": "a Docker image", "audience": "manager"},
]):
    print("-", answer)

print("\n" + "=" * 70)
print("3. stream: pieces as they arrive")
for piece in explain.stream({"topic": "Terraform state", "audience": "student"}):
    print(piece, end="", flush=True)
print()

print("\n" + "=" * 70)
print("4. a remote chain composes with local blocks, using the pipe")
shout = explain | RunnableLambda(lambda text: text.upper())
print(shout.invoke({"topic": "a CI pipeline", "audience": "student"}))

print("\n" + "=" * 70)
print("5. no LangChain needed on the caller's side: plain HTTP")
reply = httpx.post(
    "http://localhost:8000/explain/invoke",
    json={"input": {"topic": "a load balancer", "audience": "student"}},
    timeout=60,
)
print("status:", reply.status_code)
print("body  :", reply.json())

print("\n" + "=" * 70)
print("6. the input schema the server publishes (from lesson 04, part 5)")
print(httpx.get("http://localhost:8000/explain/input_schema").json())
