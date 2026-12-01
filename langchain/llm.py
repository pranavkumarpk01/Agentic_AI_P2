"""
llm.py  -  ONE function that gives every lesson a chat model.

Why this file exists (topic 2): LangChain gives every provider the same
interface, so the lesson files never mention a vendor. To switch from Gemini
to a local model, change LLM_PROVIDER in .env. Nothing else changes.
"""
import itertools

from config import (
    LLM_PROVIDER,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    OLLAMA_URL,
    OLLAMA_MODEL,
)


def get_model(temperature: float = 0.0):
    """Return a LangChain chat model for the provider chosen in .env."""
    if LLM_PROVIDER == "fake":
        return _fake_model()

    if LLM_PROVIDER == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(model=OLLAMA_MODEL, base_url=OLLAMA_URL, temperature=temperature)

    # default: gemini
    if not GEMINI_API_KEY:
        raise SystemExit(
            "GEMINI_API_KEY is missing.\n"
            "  1. Copy .env.example to .env   (cp .env.example .env)\n"
            "  2. Paste your free key from https://aistudio.google.com/apikey\n"
            "  Or set LLM_PROVIDER=ollama (local model) in .env."
        )
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=GEMINI_MODEL, temperature=temperature, google_api_key=GEMINI_API_KEY
    )


def _fake_model():
    """A stand-in model that repeats one canned reply. For plumbing demos only:
    it cannot call tools or fill structured fields, so use a real model for
    topics 3, 9, 10 and 11."""
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    reply = AIMessage(content="[fake model] This is a canned reply, no real model was called.")
    return GenericFakeChatModel(messages=itertools.cycle([reply]))
