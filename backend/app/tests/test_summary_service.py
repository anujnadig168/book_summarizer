import json
import threading
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_cache
from app.main import app
from app.services import llm_service
from app.services.cache import Cache
from app.services.chapter_service import PARSER_VERSION
from app.services.llm_service import LLMService
from app.services.summary_service import SummaryService


def make_book(chapters, size=30):
    return {
        "id": 1, "title": "Book", "author": "Author",
        "chapters": [
            {"title": f"Chapter {n}", "text": f"Anna reads chapter {n}. " * size} for n in range(1, chapters + 1)
        ],
    }


def welcome_back(cache, book, number, offset=None):
    offset = offset or len(book["chapters"][number - 1]["text"])
    return list(SummaryService(LLMService(cache)).welcome_back(book, number, offset))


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
        properties = json.get("format", {}).get("properties", {})
        if "setting" in properties:
            people = [{"name": "Anna", "note": "reads"}, {"name": "Mrs. Spoiler", "note": "is not in the text"}]
            answer = dumps({"setting": "Home", "happening": "Reading", "people": people})
        elif "Retell the story" in json["prompt"]:
            answer = "One\n\nTwo\n"
        else:
            answer = f"summary {mock.call_count} " + "words " * 200
        return MagicMock(json=lambda: {"response": answer})

    dumps = json.dumps
    with patch("httpx.post", side_effect=reply) as mock:
        yield mock


def prompts(ollama):
    return [call.kwargs["json"]["prompt"] for call in ollama.call_args_list]


def test_parts_arrive_quickest_first(cache, ollama):
    events = welcome_back(cache, make_book(5), 2)
    assert [e["type"] for e in events] == [
        "place", "scene", "progress", "chapter", "progress", "chapter", "progress", "story",
    ]
    assert [p["name"] for p in events[1]["people"]] == ["Anna"]  # not in the text, so possibly a spoiler
    assert events[-1]["full"] == ["One", "Two"]


def test_reading_on_only_pays_for_what_is_new(cache, ollama):
    first = welcome_back(cache, make_book(5), 2)
    assert ollama.call_count == 5  # scene, two chapters, two versions of the story
    assert welcome_back(cache, make_book(5), 2) == first
    assert ollama.call_count == 5
    welcome_back(cache, make_book(5), 3)
    assert ollama.call_count == 9  # scene, one chapter, two versions of the story


def test_never_sends_text_beyond_the_bookmark(cache, ollama):
    book = make_book(5)
    book["chapters"][1]["text"] = "Anna sleeps. " * 100 + "SECRET"
    welcome_back(cache, book, 2, 1300)
    assert not any("SECRET" in p or "chapter 3" in p.lower() for p in prompts(ollama))


def test_barely_started_chapter_is_not_summarized(cache, ollama):
    events = welcome_back(cache, make_book(3), 2, 30)
    assert [e["number"] for e in events if e["type"] == "chapter"] == [1]


def test_long_chapter_is_read_completely(cache, ollama):
    book = make_book(1)
    book["chapters"][0]["text"] = " ".join(f"word{n}" for n in range(10_000))
    welcome_back(cache, book, 1)
    assert {f"word{n}" for n in range(10_000)} <= set(" ".join(prompts(ollama)).split())


def test_very_long_book_fits_and_reuses_merged_groups(cache, ollama):
    welcome_back(cache, make_book(100), 99)
    before = ollama.call_count
    welcome_back(cache, make_book(100), 100)
    assert ollama.call_count - before <= 8


def test_interrupted_work_resumes(cache, ollama):
    events = SummaryService(LLMService(cache)).welcome_back(make_book(3), 3, 100)
    while next(events)["type"] != "chapter":
        pass
    events.close()  # the reader leaves after the scene and one chapter
    before = ollama.call_count
    welcome_back(cache, make_book(3), 3, 100)
    assert ollama.call_count - before == 3


def test_introduction_is_removed(cache):
    with patch("httpx.post", return_value=MagicMock(json=lambda: {"response": "Here is a summary:\n\nAnna left."})):
        assert LLMService(cache).generate("prompt", 100) == "Anna left."


def test_incomplete_json_is_an_error_and_not_cached(cache):
    with patch("httpx.post", return_value=MagicMock(json=lambda: {"response": '{"short": "An'})) as post:
        for _ in range(2):
            with pytest.raises(RuntimeError, match="incomplete"):
                LLMService(cache).generate("prompt", 100, {"type": "object"})
        assert post.call_count == 2


def test_changing_the_model_does_not_reuse_answers(cache, ollama, monkeypatch):
    LLMService(cache).generate("prompt", 100)
    monkeypatch.setattr(llm_service, "LLM_MODEL", "other")
    LLMService(cache).generate("prompt", 100)
    assert ollama.call_count == 2


def test_simultaneous_requests_share_work(cache, ollama):
    threads = [threading.Thread(target=welcome_back, args=(cache, make_book(3), 3)) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert ollama.call_count == 6


def test_api(cache, ollama):
    app.dependency_overrides[get_cache] = lambda: cache
    cache.set(f"book:{PARSER_VERSION}:1", make_book(3))
    try:
        client = TestClient(app)
        book = client.get("/api/books/1").json()
        assert book["title"] == "Book"
        assert book["chapters"][2] == {"number": 3, "title": "Chapter 3", "percent": 100}

        def locate(**body):
            return client.post("/api/books/1/locate", json=body)
        assert locate(phrase="Anna reads chapter 2").json()[0]["chapter"] == 2
        assert locate(phrase="nothing like this here").json() == []
        assert locate(percent=50).json()[0]["chapter"] == 2
        assert locate(chapter=1).json()[0]["finished_chapter"] is True
        assert locate(chapter=9).status_code == 400
        assert locate(phrase="Anna").status_code == 400
        assert locate().status_code == 422
        assert locate(chapter=1, percent=5).status_code == 422

        def stream(**body):
            reply = client.post("/api/books/1/welcome-back", json=body)
            return [json.loads(line) for line in reply.text.splitlines()]
        assert stream(chapter=1, offset=100)[-1]["type"] == "story"
        assert client.post("/api/books/1/welcome-back", json={"chapter": 1, "offset": 99999}).status_code == 400
        ollama.side_effect = httpx.ConnectError("down")
        last = stream(chapter=3, offset=100)[-1]
        assert last["type"] == "error" and "Could not reach Ollama" in last["message"]
    finally:
        app.dependency_overrides.clear()
