import hashlib
import json
import re
from typing import Any, Callable, Optional, Tuple

import httpx

from app.core.config import LLM_MODEL, LLM_NUM_CTX, LLM_TIMEOUT_SECONDS, OLLAMA_HOST
from app.services.cache import Cache

# Well under the 0.75 words that a token is on average, to leave room for going over.
SHORTER_WORDS_PER_TOKEN = 0.35

SYSTEM_PROMPT = (
    "You summarize books for readers who have not finished them. Use only the text you are given. "
    "Never add anything you know about the book from elsewhere, and never hint at later events."
)


class LLMService:
    """Text generation with Ollama. Answers are cached by the exact request that produced them."""

    def __init__(self, cache: Cache, before_request: Callable[[], None] = lambda: None):
        """before_request is called when the model is needed, and can raise an exception to stop"""
        self.cache = cache
        self.before_request = before_request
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
        # The version is for answers saved before ones that were cut off were noticed.
        key = "llm:2:" + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        cached = self.cache.get(key)
        if cached is not None:
            return cached

        self.before_request()
        answer, cut_off = self._request(payload)
        if cut_off and not schema:
            words = int(max_tokens * SHORTER_WORDS_PER_TOKEN)
            shorter = f"{prompt}\n\nBe brief: write at most {words} words, and finish your last sentence."
            answer, cut_off = self._request({**payload, "prompt": shorter})
            if cut_off:
                answer = _complete_sentences(answer)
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

    @staticmethod
    def _request(payload: dict) -> Tuple[str, bool]:
        """The model's answer, and whether it was cut off at the maximum length"""
        try:
            response = httpx.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=LLM_TIMEOUT_SECONDS)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise RuntimeError(f"Ollama returned error {e.response.status_code}: {e.response.text}") from e
        except httpx.RequestError as e:
            raise RuntimeError(f"Could not reach Ollama at {OLLAMA_HOST}. Is it running? ({e!r})") from e
        data = response.json()
        return data.get("response", "").strip(), data.get("done_reason") == "length"


def _complete_sentences(text: str) -> str:
    """Leave out an unfinished sentence at the end, unless it is all there is"""
    ends = [m.end() for m in re.finditer(r"(?<!\bMr)(?<!\bMrs)(?<!\bDr)(?<!\bSt)[.!?][\"”’)]*(?=\s|\Z)", text)]
    return text[:ends[-1]] if ends else text
