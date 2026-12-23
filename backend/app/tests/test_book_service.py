from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.services import book_service
from app.services.book_service import BookNotSupported, BookService
from app.services.cache import Cache
from app.services.chapter_service import PARSER_VERSION

TEXT = "\n\n\n".join(f"CHAPTER {n}\n\n" + f"Story {n}. " * 100 for n in ("I", "II", "III"))


def response(json=None, content=b""):
    return MagicMock(json=MagicMock(return_value=json), content=content)


def test_catalogue_is_remembered_and_survives_an_outage(tmp_path, monkeypatch):
    cache = Cache(str(tmp_path / "cache.db"))
    with patch("httpx.get", return_value=response({"count": 1, "results": []})) as get:
        first = BookService.get_books(cache, "Test", 2)
        assert BookService.get_books(cache, " test ", 2) == first
        assert get.call_count == 1
        assert get.call_args.kwargs["params"] == {"search": "test", "page": 2}

    monkeypatch.setattr(book_service, "CATALOGUE_SECONDS", 0)
    with patch("httpx.get", side_effect=httpx.ReadTimeout("slow")):
        assert BookService.get_books(cache, "test", 2) == first
        with pytest.raises(httpx.ReadTimeout):
            BookService.get_books(cache, "other", 1)


def test_book_is_downloaded_once_and_falls_back_to_text(tmp_path):
    cache = Cache(str(tmp_path / "cache.db"))
    details = {
        "title": "Test Book",
        "authors": [{"name": "A"}, {"name": "B"}],
        "formats": {"application/epub+zip": "http://x/1.epub", "text/plain; charset=utf-8": "http://x/1.txt"},
    }
    replies = [response(details), response(content=b"not a zip"), response(content=TEXT.encode())]
    with patch("httpx.get", side_effect=replies) as get:
        first = BookService.get_book_with_chapters(1, cache)
        second = BookService.get_book_with_chapters(1, cache)
    assert get.call_count == 3
    assert first == second
    assert first["author"] == "A, B"
    assert [c["title"] for c in first["chapters"]] == ["CHAPTER I", "CHAPTER II", "CHAPTER III"]


def test_book_without_text_is_rejected_and_not_cached(tmp_path):
    cache = Cache(str(tmp_path / "cache.db"))
    with patch("httpx.get", return_value=response({"title": "Audio", "formats": {"audio/mpeg": "http://x"}})):
        with pytest.raises(BookNotSupported):
            BookService.get_book_with_chapters(1, cache)
    assert cache.get(f"book:{PARSER_VERSION}:1") is None
