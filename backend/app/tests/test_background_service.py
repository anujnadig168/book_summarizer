import asyncio
import json
import threading
import time
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.main import app
from app.services import background_service
from app.services.background_service import BackgroundSummaries, on_battery
from app.services.cache import Cache
from app.services.chapter_service import PARSER_VERSION
from app.tests.test_summary_service import make_book, welcome_back


class Model:
    """Stands in for Ollama. Each request waits until it is let through."""

    def __init__(self):
        self.prompts = []
        self.open = threading.Event()
        self.open.set()

    def __call__(self, url, json, timeout):
        self.prompts.append(json["prompt"])
        assert self.open.wait(5)
        properties = json.get("format", {}).get("properties", {})
        answer = "Anna read."
        if "people" in properties:
            answer = '{"happening": "Reading", "people": []}'
        elif "clue" in properties:
            answer = '{"clue": "Anna reads", "setting": "Home"}'
        return MagicMock(json=lambda: {"response": answer})

    def chapters(self):
        return [int(p.split("(Chapter ")[1].split(",")[0]) for p in self.prompts if "PASSAGE:" in p]


def wait_until(condition):
    deadline = time.time() + 5
    while not condition():
        assert time.time() < deadline, "timed out"
        time.sleep(0.005)


@pytest.fixture
def cache(tmp_path):
    return Cache(str(tmp_path / "cache.db"))


@pytest.fixture
def model():
    with patch("httpx.post", side_effect=Model()) as mock:
        yield mock.side_effect


@pytest.fixture
def background(monkeypatch):
    monkeypatch.setattr(background_service, "BACKGROUND_SUMMARIES", True)
    monkeypatch.setattr(background_service, "BATTERY_CHECK_SECONDS", 0.01)
    monkeypatch.setattr(background_service, "on_battery", lambda: False)
    service = BackgroundSummaries()
    monkeypatch.setattr(routes, "background", service)
    yield service
    wait_until(lambda: service._job is None)


def test_recap_uses_what_is_ready_and_nothing_past_the_bookmark(cache, model, background):
    book = make_book(9)
    background.prepare(book, 2, cache)
    wait_until(lambda: background._job is None)
    assert model.chapters() == [1, 2, 3, 4, 5]  # up to three past the bookmark
    model.prompts.clear()
    events = welcome_back(cache, book, 2)
    assert model.chapters() == []
    assert [e["number"] for e in events if e["type"] == "chapter"] == [1, 2]
    assert not any(f"Chapter {n}" in p or f"chapter {n}" in p for n in range(3, 10) for p in model.prompts)


def test_status(cache, model, background, monkeypatch):
    def state(book_id=1):
        return tuple(background.status(book_id).values())
    assert state() == ("idle", 0, 0)
    background.prepare(make_book(2), None, cache)
    wait_until(lambda: background._job is None)
    assert state() == ("ready", 2, 2)
    assert state(2) == ("idle", 0, 0)
    model.open.clear()
    model.prompts.clear()
    background.prepare(make_book(6), 1, cache)
    wait_until(lambda: model.prompts)
    assert state() == ("working", 2, 4)  # the first two were done before
    with background.paused():
        assert state() == ("paused", 2, 4)
    monkeypatch.setattr(background_service, "on_battery", lambda: True)
    assert state() == ("battery", 2, 4)
    monkeypatch.setattr(background_service, "on_battery", lambda: False)
    model.open.set()
    wait_until(lambda: background._job is None)
    assert state() == ("ready", 4, 4)


def test_without_a_bookmark_only_the_first_chapters(cache, model, background):
    background.prepare(make_book(30), None, cache)
    wait_until(lambda: background._job is None)
    assert model.chapters() == list(range(1, 21))


def test_makes_way_for_a_recap(cache, model, background):
    book = make_book(6)
    model.open.clear()
    background.prepare(book, 3, cache)
    wait_until(lambda: model.prompts)
    with background.paused():
        model.open.set()
        assert welcome_back(cache, book, 1)[-1]["type"] == "story"  # not blocked by the unfinished chapter
        time.sleep(0.05)
        assert set(model.chapters()) == {1}
    wait_until(lambda: background._job is None)
    assert model.chapters() == [1, 2, 3, 4, 5, 6]  # none of them twice


def test_opening_another_book_takes_over(cache, model, background):
    model.open.clear()
    background.prepare(make_book(9), None, cache)
    wait_until(lambda: model.prompts)
    background.prepare({**make_book(2), "id": 2, "title": "Other"}, None, cache)
    model.open.set()
    wait_until(lambda: background._job is None)
    assert ['"Book"' in p for p in model.prompts] == [True, False, False]


def test_waits_on_battery(cache, model, background, monkeypatch):
    monkeypatch.setattr(background_service, "on_battery", lambda: True)
    background.prepare(make_book(1), None, cache)
    time.sleep(0.05)
    assert not model.prompts
    monkeypatch.setattr(background_service, "on_battery", lambda: False)
    wait_until(lambda: model.chapters() == [1])


def test_survives_an_error(cache, model, background):
    with patch("httpx.post", side_effect=ValueError("broken")):
        background.prepare(make_book(1), None, cache)
        wait_until(lambda: background._job is None)
    assert background.status(1)["state"] == "idle"
    background.prepare(make_book(1), None, cache)
    wait_until(lambda: model.chapters() == [1])


def test_can_be_turned_off(cache, model, background, monkeypatch):
    monkeypatch.setattr(background_service, "BACKGROUND_SUMMARIES", False)
    background.prepare(make_book(1), None, cache)
    assert background._job is None and background._thread is None


def test_api(cache, model, background):
    app.dependency_overrides[routes.get_cache] = lambda: cache
    cache.set(f"book:{PARSER_VERSION}:1", make_book(9))
    try:
        client = TestClient(app)
        assert client.post("/api/books/1/prepare", json={"chapter": 1}).status_code == 202
        wait_until(lambda: background._job is None)
        assert model.chapters() == [1, 2, 3, 4]
        assert client.get("/api/books/1/prepare").json() == {"state": "ready", "done": 4, "total": 4}
        reply = client.post("/api/books/1/welcome-back", json={"chapter": 3, "offset": 500})
        assert json.loads(reply.text.splitlines()[-1])["type"] == "story"
        wait_until(lambda: background._job is None)
        assert model.chapters()[-2:] == [5, 6]
        assert background._recaps == 0
    finally:
        app.dependency_overrides.clear()


def test_goes_on_when_the_reader_leaves_during_a_recap(cache, model, background):
    app.dependency_overrides[routes.get_cache] = lambda: cache
    cache.set(f"book:{PARSER_VERSION}:1", make_book(9))
    body = b'{"chapter": 4, "offset": 500}'
    sent = []

    async def leave_after_the_first_part():
        left = asyncio.Event()
        messages = iter([{"type": "http.request", "body": body}])

        async def receive():
            if message := next(messages, None):
                return message
            await left.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)
            if message.get("body"):
                left.set()

        await app({
            "type": "http", "method": "POST", "path": "/api/books/1/welcome-back", "query_string": b"",
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
            "asgi": {"version": "3.0", "spec_version": "2.3"},
        }, receive, send)

    try:
        asyncio.run(leave_after_the_first_part())
        assert not any(b'"story"' in message.get("body", b"") for message in sent)
        assert background._recaps == 0
        wait_until(lambda: background._job is None)
        assert model.chapters() == [1, 2, 3, 4, 5, 6, 7]
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("supplies, expected", [
    ({"AC": ("Mains", "1"), "BAT0": ("Battery", None)}, False),
    ({"AC": ("Mains", "0"), "BAT0": ("Battery", None)}, True),
    ({"AC": ("Mains", "0"), "USB": ("Mains", "1")}, False),
    ({}, False),
])
def test_on_battery(tmp_path, supplies, expected):
    for name, (kind, online) in supplies.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / "type").write_text(kind + "\n")
        if online:
            (tmp_path / name / "online").write_text(online + "\n")
    assert on_battery(str(tmp_path)) is expected
