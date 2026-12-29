"""Gemini text generation helper using gemini-3.5-flash-lite.

Replaces the previous ChatGPT UI-based text generation with a direct call to
the Gemini API. The model is strictly gemini-3.5-flash-lite.
"""
import os
import time

from google import genai

from .config import CONFIG

_MODEL = CONFIG.get("gemini_model", "gemini-3.5-flash-lite")
_MAX_RETRIES = 3


def _client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing in environment/.env")
    return genai.Client(api_key=api_key)


def generate_text(prompt: str) -> str:
    """Send a prompt to Gemini and return the raw response text."""
    last_err = None
    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            client = _client()
            response = client.models.generate_content(
                model=_MODEL,
                contents=prompt,
            )
            text = (response.text or "").strip()
            if text:
                return text
            raise RuntimeError("Empty response from Gemini")
        except Exception as err:
            last_err = err
            print(f"[WARNING] Gemini generate_content attempt {attempt} failed: {err}", flush=True)
            if attempt < _MAX_RETRIES:
                time.sleep(2)
    raise RuntimeError(f"Gemini text generation failed after {_MAX_RETRIES} attempts: {last_err}")
