"""
config.py  -  all settings in ONE place.
Every other file imports from here, so students only look here to see which
model and which key are being used.

Keys are read from the .env file. Never type a real key into this file.
"""
import os
from dotenv import load_dotenv

load_dotenv()  # reads .env (your secrets) into environment variables

# ---- Which model provider to use ------------------------------------------
#   gemini : Google Gemini through Google AI Studio (free tier)   <- default
#   ollama : a model running on your own laptop through Ollama
#   fake   : canned replies, no key and no internet (plumbing demos only)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()

# ---- Gemini ---------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# ---- Ollama (local) -------------------------------------------------------
# Tool calling (topics 10 and 11) needs a model that supports tools,
# for example llama3.1 or qwen2.5.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
