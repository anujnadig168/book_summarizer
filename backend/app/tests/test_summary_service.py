import threading
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_cache
from app.main import app
from app.services import llm_service
from app.services.cache import Cache
from app.services.llm_service import LLMService
from app.services.summary_service import SummaryService


def make_book(chapters, size=30):
    return {
        "id": 1, "title": "Book", "author": "Author",
        "chapters": [{"title": f"Chapter {n}", "text": f"Text of chapter {n}. " * size} for n in range(1, chapters + 1)],
    }


@pytest.fixture
def cache(tmp_path):
    return Cache(str(tmp_path / "cache.db"))


@pytest.fixture
def ollama():
    """Stands in for Ollama, and checks that every request fits the context window."""
    def reply(url, json, timeout):
        options = json["options"]
        prompt_tokens = len((json["system"] + json["prompt"]).encode()) / 3
        assert prompt_tokens + options["num_predict"] <= options["num_ctx"]
        return MagicMock(json=lambda: {"response": f"summary {mock.call_count} " + "words " * 200})

    with patch("httpx.post", side_effect=reply) as mock:
        yield mock


def test_later_chapter_only_pays_for_what_is_new(cache, ollama):
    service = SummaryService(LLMService(cache))
    first = service.summarize(make_book(5), 2)
    assert ollama.call_count == 3  # two chapters and a recap
    assert service.summarize(make_book(5), 2) == first
    assert ollama.call_count == 3
    service.summarize(make_book(5), 3)
    assert ollama.call_count == 5  # one chapter and a recap


def test_never_sends_chapters_the_reader_has_not_reached(cache, ollama):
    SummaryService(LLMService(cache)).summarize(make_book(5), 2)
    assert not any("chapter 3" in call.kwargs["json"]["prompt"].lower() for call in ollama.call_args_list)


def test_long_chapter_is_read_completely(cache, ollama):
    book = make_book(1)
    book["chapters"][0]["text"] = " ".join(f"word{n}" for n in range(10_000))
    SummaryService(LLMService(cache)).summarize(book, 1)
    sent = " ".join(call.kwargs["json"]["prompt"] for call in ollama.call_args_list).split()
    assert {f"word{n}" for n in range(10_000)} <= set(sent)


def test_very_long_book_fits_and_reuses_merged_groups(cache, ollama):
    service = SummaryService(LLMService(cache))
    service.summarize(make_book(100), 99)
    before = ollama.call_count
    service.summarize(make_book(100), 100)
    assert ollama.call_count - before <= 6


def test_failed_request_resumes_and_failure_is_not_cached(cache, ollama):
    working = ollama.side_effect
    ollama.side_effect = [working("", {"system": "", "prompt": "", "options": {"num_predict": 1, "num_ctx": 9}}, 1),
                          httpx.ConnectError("down")]
    service = SummaryService(LLMService(cache))
    with pytest.raises(RuntimeError, match="Could not reach Ollama"):
        service.summarize(make_book(2), 2)
    ollama.side_effect = working
    before = ollama.call_count
    service.summarize(make_book(2), 2)
    assert ollama.call_count - before == 2  # chapter 1 was kept


def test_changing_the_model_does_not_reuse_answers(cache, ollama, monkeypatch):
    LLMService(cache).generate("prompt", 100)
    monkeypatch.setattr(llm_service, "LLM_MODEL", "other")
    LLMService(cache).generate("prompt", 100)
    assert ollama.call_count == 2


def test_simultaneous_requests_share_work(cache, ollama):
    threads = [
        threading.Thread(target=lambda: SummaryService(LLMService(cache)).summarize(make_book(3), 3))
        for _ in range(4)
    ]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert ollama.call_count == 4


def test_api(cache, ollama):
    app.dependency_overrides[get_cache] = lambda: cache
    cache.set("book:1:1", make_book(3))
    try:
        client = TestClient(app)
        assert client.get("/api/books/1/chapters").json()[2] == {"number": 3, "title": "Chapter 3"}
        body = client.post("/api/summarize", json={"book_id": 1, "chapter": 2}).json()
        assert body["book_title"] == "Book"
        assert [c["number"] for c in body["chapters"]] == [1, 2]
        assert client.post("/api/summarize", json={"book_id": 1, "chapter": 4}).status_code == 400
        assert client.post("/api/summarize", json={"book_id": 1, "chapter": 0}).status_code == 422
        ollama.side_effect = httpx.ConnectError("down")
        assert client.post("/api/summarize", json={"book_id": 1, "chapter": 3}).status_code == 502
    finally:
        app.dependency_overrides.clear()
