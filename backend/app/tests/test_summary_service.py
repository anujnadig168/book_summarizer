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
from app.services.name_service import NameChecker
from app.services.summary_service import SummaryService, _story_parts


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
        if "enum" in properties.get("people", {}).get("items", {}):
            answer = dumps({"people": properties["people"]["items"]["enum"]})
        elif "setting" in properties:
            answer = dumps({"clue": "Anna reads", "setting": "Home"})
        elif "people" in properties:
            people = [{"name": "Anna", "note": "reads"}, {"name": "Mrs. Spoiler", "note": "is not in the text"}]
            answer = dumps({"happening": "Reading", "people": people})
        elif "Jog their memory" in json["prompt"]:
            answer = "They read. They read more."
        elif "Retell" in json["prompt"]:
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
        "place", "scene", "progress", "chapter", "progress", "chapter", "progress", "paragraphs", "story", "done",
    ]
    assert [p["name"] for p in events[1]["people"]] == ["Anna"]  # not in the text, so possibly a spoiler
    assert events[-2]["full"] == ["One", "Two"]


def test_reading_on_only_pays_for_what_is_new(cache, ollama):
    first = welcome_back(cache, make_book(5), 2)
    assert ollama.call_count == 6  # scene, its setting, two chapters, one part of the story, short version
    assert welcome_back(cache, make_book(5), 2) == first
    assert ollama.call_count == 6
    welcome_back(cache, make_book(5), 3)
    assert ollama.call_count == 10  # scene, its setting, one chapter, one part (short version: same story as before)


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


def test_passages_come_with_what_was_just_before(cache, ollama):
    book = make_book(2)
    book["chapters"][1]["text"] = " ".join(f"word{n}" for n in range(3000))
    welcome_back(cache, book, 2)
    first_chapter, first, second, *_ = [p for p in prompts(ollama) if "PASSAGE:" in p]
    assert "JUST BEFORE" not in first_chapter and "JUST BEFORE" not in first
    before, passage = second.split("PASSAGE:")
    last_word = first.split()[-1]
    assert before.split()[-1] == last_word and last_word not in passage.split()
    assert "summary 4" in before or "words words" in before


def test_very_long_book_fits_and_reuses_merged_groups(cache, ollama):
    welcome_back(cache, make_book(100), 99)
    before = ollama.call_count
    welcome_back(cache, make_book(100), 100)
    assert ollama.call_count - before <= 9


def test_interrupted_work_resumes(cache, ollama):
    events = SummaryService(LLMService(cache)).welcome_back(make_book(3), 3, 100)
    while next(events)["type"] != "chapter":
        pass
    events.close()  # the reader leaves after the scene and one chapter
    before = ollama.call_count
    welcome_back(cache, make_book(3), 3, 100)
    assert ollama.call_count - before == 3


def answers(*replies):
    return patch("httpx.post", side_effect=[MagicMock(json=lambda r=r: {"response": r}) for r in replies])


@pytest.mark.parametrize("clue, setting, expected", [
    ("Anna reads, chapter 2", "In the library", "In the library"),
    ("Anna sat in the library", "In the library", ""),  # the clue is made up
    ("Anna reads", "In the library at Pemberley", ""),  # the place is not in the text
    ("", "In the library", ""),
])
def test_setting_must_be_based_on_the_text(cache, clue, setting, expected):
    book = make_book(3, size=500)
    with answers(json.dumps({"clue": clue, "setting": setting})):
        assert SummaryService(LLMService(cache))._find_setting(book, 2, 9000) == expected


def test_unknown_names_are_tried_again_then_left_out(cache):
    names = NameChecker("There Anna met Bertha.")
    service = SummaryService(LLMService(cache))
    with answers("So Anna met Claude.", "So Anna met Berthe.") as post:
        assert service._write("prompt", 100, names) == "So Anna met Bertha."
        assert "Claude" in post.call_args.kwargs["json"]["prompt"]
    with answers("So Anna met Claude.", "So Anna left. Then Claude came."):
        assert service._write("another prompt", 100, names) == "So Anna left."


def test_story_parts():
    def sizes(count):
        parts = _story_parts([str(n) for n in range(count)])
        assert [n for part in parts for n in part] == [str(n) for n in range(count)]
        return [len(part) for part in parts]
    assert sizes(2) == [2]
    assert sizes(3) == [3]
    assert sizes(10) == [3, 3, 1, 3]
    assert sizes(15) == [3, 3, 3, 3, 3]
    assert sizes(16) == [6, 6, 1, 3]
    assert all(len(sizes(count)) <= 5 for count in range(1, 200))


def test_story_is_told_in_parts(cache, ollama):
    events = welcome_back(cache, make_book(5), 5)
    assert [e["paragraphs"] for e in events if e["type"] == "paragraphs"] == [["One", "Two"]] * 2
    assert events[-2]["full"] == ["One", "Two"] * 2
    earlier, recent = [p for p in prompts(ollama) if "Retell" in p]
    assert "Chapter 2:" in earlier and "Chapter 3:" not in earlier
    assert "Chapter 5:" in recent and "Chapter 2:" not in recent and "last chapters they read" in recent


@pytest.mark.parametrize("second, reason, expected", [
    ("Anna left.", "stop", "Anna left."),
    ("Anna met Mr. Bo. “Hi!” Then Mr. B", "length", "Anna met Mr. Bo. “Hi!”"),
])
def test_answer_that_is_cut_off_is_shortened(cache, second, reason, expected):
    replies = [{"response": "Anna went to", "done_reason": "length"}, {"response": second, "done_reason": reason}]
    with patch("httpx.post", side_effect=[MagicMock(json=lambda r=r: r) for r in replies]) as post:
        assert LLMService(cache).generate("prompt", 100) == expected
        assert "at most 35 words" in post.call_args.kwargs["json"]["prompt"]
        assert LLMService(cache).generate("prompt", 100) == expected
        assert post.call_count == 2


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
    assert ollama.call_count == 7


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
        assert stream(chapter=1, offset=100)[-1]["type"] == "done"
        assert client.post("/api/books/1/welcome-back", json={"chapter": 1, "offset": 99999}).status_code == 400
        ollama.side_effect = httpx.ConnectError("down")
        last = stream(chapter=3, offset=100)[-1]
        assert last["type"] == "error" and "Could not reach Ollama" in last["message"]
    finally:
        app.dependency_overrides.clear()


def test_characters_stop_at_the_bookmark(cache, ollama):
    book = make_book(3)
    book["chapters"][1]["text"] = "Then Mr. Hill met Anna in the old garden. " * 20 + "Then Mr. Hill died in his sleep at last."
    book["chapters"][2]["text"] = "Then Anna Hill, the widow of Mr. Hill, wept for him. " * 20
    offset = book["chapters"][1]["text"].index("Then Mr. Hill died")
    cards = {e["name"]: e for e in welcome_back(cache, book, 2, offset) if e["type"] == "character"}
    assert set(cards) == {"Anna", "Mr. Hill"}
    assert cards["Mr. Hill"]["chapters"] == [2]
    assert not any(word in json.dumps(cards) for word in ("died", "widow"))
    assert not any(word in prompt for prompt in prompts(ollama) for word in ("died", "widow"))


def test_unsupported_event_is_tried_again_then_left_out(cache):
    service = SummaryService(LLMService(cache))
    wrong = {"Anna died.": "a death"}
    find = lambda answer: {sentence: problem for sentence, problem in wrong.items() if sentence in answer}  # noqa: E731
    with patch.object(service.llm, "generate", side_effect=["Anna died. She read.", "She read."]) as generate:
        assert service._write("Tell", 100, NameChecker("Anna"), find) == "She read."
        assert "- a death" in generate.call_args.args[0]
    with patch.object(service.llm, "generate", return_value="She read. Anna died. She slept."):
        assert service._write("Tell", 100, NameChecker("Anna"), find) == "She read. She slept."
