import hashlib
import json
import re
from typing import Any, Optional

import httpx

from app.core.config import LLM_MODEL, LLM_NUM_CTX, LLM_TIMEOUT_SECONDS, OLLAMA_HOST
from app.services.cache import Cache

SYSTEM_PROMPT = (
    "You summarize books for readers who have not finished them. Use only the text you are given. "
    "Never add anything you know about the book from elsewhere, and never hint at later events."
)


class LLMService:
    """Text generation with Ollama. Answers are cached by the exact request that produced them."""

    def __init__(self, cache: Cache):
        self.cache = cache
        self.num_ctx = LLM_NUM_CTX

    def generate(self, prompt: str, max_tokens: int, schema: Optional[dict] = None) -> Any:
        """Answer a prompt with text, or with parsed JSON when a JSON schema is given"""
        payload = {
            "model": LLM_MODEL,
            "system": SYSTEM_PROMPT,
            "prompt": prompt,
            "stream": False,
            "options": {"num_ctx": self.num_ctx, "num_predict": max_tokens, "temperature": 0.2},
        }
        if schema:
            payload["format"] = schema
        # Hashing the whole request means a new model, prompt or setting never gets old answers.
        key = "llm:" + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        cached = self.cache.get(key)
        if cached is not None:
            return cached

        try:
            response = httpx.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=LLM_TIMEOUT_SECONDS)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise RuntimeError(f"Ollama returned error {e.response.status_code}: {e.response.text}") from e
        except httpx.RequestError as e:
            raise RuntimeError(f"Could not reach Ollama at {OLLAMA_HOST}. Is it running? ({e!r})") from e

        answer = response.json().get("response", "").strip()
        if schema:
            try:
                answer = json.loads(answer)
            except json.JSONDecodeError as e:
                raise RuntimeError("The model returned an incomplete answer. Please try again.") from e
        else:
            # Small models like to announce their answer: "Here is a summary of the passage:"
            answer = re.sub(r"\A(?:here(?:'s| is| are)|sure)\b[^\n]*:\s*\n+", "", answer, flags=re.IGNORECASE)
        if not answer:
            raise RuntimeError("Ollama returned an empty answer")
        self.cache.set(key, answer)
        return answer
