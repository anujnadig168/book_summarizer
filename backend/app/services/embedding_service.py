import hashlib
import json
from array import array
from base64 import b64decode, b64encode
from typing import List, NamedTuple, Sequence

import httpx

from app.core.config import LLM_TIMEOUT_SECONDS, OLLAMA_HOST
from app.services.cache import Cache

BATCH = 32


class EmbeddingModel(NamedTuple):
    """A model, and how it expects questions and texts to be written"""
    name: str
    question: str
    text: str


EMBEDDING_GEMMA = EmbeddingModel(
    "embeddinggemma", "task: search result | query: {question}", "title: {title} | text: {text}"
)


class EmbeddingService:
    """Turns texts into lists of numbers that are close together when the texts mean similar things."""

    def __init__(self, cache: Cache, model: EmbeddingModel = EMBEDDING_GEMMA):
        self.cache = cache
        self.model = model

    def embed_question(self, question: str) -> Sequence[float]:
        return self._request([self.model.question.format(question=question)])[0]

    def embed_texts(self, title: str, texts: Sequence[str]) -> List[Sequence[float]]:
        """Embed the texts of one chapter. They are cached together."""
        if not texts:
            return []
        inputs = [self.model.text.format(title=title, text=" ".join(text.replace("_", "").split())) for text in texts]
        key = "embeddings:1:" + hashlib.sha256(json.dumps([self.model.name, inputs]).encode()).hexdigest()
        saved = self.cache.get(key)
        if saved is None:
            vectors = [vector for i in range(0, len(inputs), BATCH) for vector in self._request(inputs[i:i + BATCH])]
            saved = [b64encode(array("f", vector).tobytes()).decode() for vector in vectors]
            self.cache.set(key, saved)
        return [array("f", b64decode(vector)) for vector in saved]

    def _request(self, inputs: List[str]) -> List[List[float]]:
        # An error is better than a text that is cut off without anyone noticing.
        payload = {"model": self.model.name, "input": inputs, "truncate": False}
        try:
            response = httpx.post(f"{OLLAMA_HOST}/api/embed", json=payload, timeout=LLM_TIMEOUT_SECONDS)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise RuntimeError(f"Ollama returned error {e.response.status_code}: {e.response.text}") from e
        except httpx.RequestError as e:
            raise RuntimeError(f"Could not reach Ollama at {OLLAMA_HOST}. Is it running? ({e!r})") from e
        return response.json()["embeddings"]
