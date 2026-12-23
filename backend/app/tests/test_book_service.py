import asyncio
from unittest.mock import MagicMock, patch

import pytest

from app.services.book_service import BookNotSupported, BookService
from app.services.cache import Cache

TEXT = "\n\n\n".join(f"CHAPTER {n}\n\n" + f"Story {n}. " * 100 for n in ("I", "II", "III"))


def response(json=None, content=b""):
    return MagicMock(json=MagicMock(return_value=json), content=content)


@patch("httpx.AsyncClient.get")
def test_get_books(mock_get):
    mock_get.return_value = response({"count": 1, "results": [{"id": 1, "title": "Test Book"}]})
    result = asyncio.run(BookService.get_books(search_query="test", page=2))
    assert result["results"][0]["title"] == "Test Book"
    assert mock_get.call_args.kwargs["params"] == {"search": "test", "page": 2}


@patch("httpx.AsyncClient.get")
def test_get_book_by_id(mock_get):
    mock_get.return_value = response({"id": 1, "title": "Test Book"})
    assert asyncio.run(BookService.get_book_by_id(1))["title"] == "Test Book"
    mock_get.assert_called_once()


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
    assert cache.get("book:1:1") is None
