from dotenv import load_dotenv, find_dotenv
from google import genai
from google.genai import types
import os

load_dotenv(find_dotenv(), override=True)

# Model used for all agent LLM calls
GEMINI_CHAT_MODEL = "gemini-2.0-flash"


def _get_client() -> genai.Client:
    """Always create client with the current env key so .env reloads work."""
    print(os.getenv("GEMINI_API_KEY"))
    return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def call_gemini(
    prompt: str,
    system: str = "",
    temperature: float = 0.0,
    max_tokens: int = 512,
) -> str:
    """
    Send a prompt to Gemini and return the text response.
    Follows the same interface as call_llm() in hospital_agent.py.
    """
    print('testing')
    load_dotenv(find_dotenv(), override=True)   # pick up any key rotation
    client = _get_client()

    full_prompt = f"{system}\n\n{prompt}".strip() if system else prompt

    config = types.GenerateContentConfig(
        temperature=temperature,
        max_output_tokens=max_tokens,
    )

    response = client.models.generate_content(
        model=GEMINI_CHAT_MODEL,
        contents=full_prompt,
        config=config,
    )

    return response.text.strip()
