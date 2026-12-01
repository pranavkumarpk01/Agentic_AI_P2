"""
00_setup_check.py  -  run this FIRST. It checks your setup in about 10 seconds.

TOPIC 1: the big picture.
WHAT YOU LEARN: how the course is wired (config.py -> llm.py -> every lesson)
and that your packages and API key work before we start.

RUN:  python 00_setup_check.py
"""
import sys
from importlib.metadata import version, PackageNotFoundError

from config import LLM_PROVIDER, GEMINI_MODEL, OLLAMA_MODEL
from util import banner

banner("1. Python version")
print(sys.version.split()[0])
if sys.version_info < (3, 10):
    print("WARNING: use Python 3.10 or newer (3.11+ recommended).")

banner("2. Packages")
for pkg in ["langchain", "langchain-core", "langchain-google-genai",
            "langchain-ollama", "langgraph", "python-dotenv"]:
    try:
        print(f"  OK       {pkg:26s} {version(pkg)}")
    except PackageNotFoundError:
        print(f"  MISSING  {pkg:26s} -> pip install -r requirements.txt")

banner("3. Provider chosen in .env")
model_name = {"gemini": GEMINI_MODEL, "ollama": OLLAMA_MODEL}.get(LLM_PROVIDER, "canned replies")
print(f"  LLM_PROVIDER = {LLM_PROVIDER}   model = {model_name}")

banner("4. One tiny model call")
from llm import get_model

try:
    reply = get_model().invoke("Reply with the single word: ready")
    print("  Model said:", reply.text)
    print("\nAll good. Setup works.")
except SystemExit:
    raise
except Exception as error:  # show a friendly hint instead of a long traceback
    print("  The call failed:", type(error).__name__, "-", str(error)[:200])
    print("  Check your key in .env, your internet connection, or switch LLM_PROVIDER.")
