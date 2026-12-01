# common.py - shared helpers used by every example.
import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()  # reads GOOGLE_API_KEY from the .env file


def get_llm(temperature: float = 0.2) -> ChatGoogleGenerativeAI:
    """Create a Gemini chat model. Every example uses this one function."""
    if not os.getenv("GOOGLE_API_KEY"):
        raise SystemExit(
            "GOOGLE_API_KEY is missing. Copy .env.example to .env and add your key (see setup.md)."
        )
    return ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        temperature=temperature,
    )


def show(label: str, data: dict, max_len: int = 300) -> None:
    """Print our 'state' dictionary so you can see what changed."""
    print(f"\n=== {label} ===")
    for key, value in data.items():
        text = str(value).replace("\n", " | ")
        if len(text) > max_len:
            text = text[:max_len] + "..."
        print(f"  {key}: {text}")
