from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import FRONTEND_ORIGIN
from app.main import app
from app.services.book_service import BookNotFound, BookNotSupported, BookService
from app.services.cache import Cache
from app.services.chapter_service import PARSER_VERSION

TEXT = "\n\n\n".join(f"CHAPTER {n}\n\n" + f"Story {n}. " * 100 for n in ("I", "II", "III"))


def response(content=b"", status_code=200):
    return MagicMock(status_code=status_code, content=content)


@pytest.fixture
def cache(tmp_path):
    return Cache(str(tmp_path / "cache.db"))


@pytest.fixture
def catalogue():
    details = {"id": 1, "title": "Test Book", "authors": [{"name": "A"}, {"name": "B"}]}
    return MagicMock(get=lambda book_id: details if book_id == 1 else None)


def test_book_is_downloaded_once_and_falls_back_to_text(cache, catalogue):
    replies = [response(b"not a zip"), response(TEXT.encode())]
    with patch("httpx.get", side_effect=replies) as get:
        first = BookService.get_book_with_chapters(1, cache, catalogue)
        second = BookService.get_book_with_chapters(1, cache, catalogue)
    assert [call.args[0].rpartition("/")[2] for call in get.call_args_list] == ["1.epub3.images", "1.txt.utf-8"]
    assert first == second
    assert first["title"] == "Test Book" and first["author"] == "A, B"
    assert [c["title"] for c in first["chapters"]] == ["CHAPTER I", "CHAPTER II", "CHAPTER III"]


def test_book_without_text_is_rejected_and_not_cached(cache, catalogue):
    with patch("httpx.get", return_value=response(status_code=404)):
        with pytest.raises(BookNotSupported):
            BookService.get_book_with_chapters(1, cache, catalogue)
    assert cache.get(f"book:{PARSER_VERSION}:1") is None


def test_unknown_book(cache, catalogue):
    with pytest.raises(BookNotFound):
        BookService.get_book_with_chapters(2, cache, catalogue)


def test_cover_can_be_read_by_the_website():
    with patch("httpx.get", return_value=response(b"picture")) as get:
        reply = TestClient(app).get("/api/books/1342/cover", headers={"Origin": FRONTEND_ORIGIN})
    assert get.call_args.args[0].endswith("/cache/epub/1342/pg1342.cover.medium.jpg")
    assert reply.content == b"picture" and reply.headers["content-type"] == "image/jpeg"
    assert reply.headers["access-control-allow-origin"] == FRONTEND_ORIGIN


def test_missing_cover():
    with patch("httpx.get", return_value=response(status_code=404)):
        assert TestClient(app).get("/api/books/1/cover").status_code == 404
    with patch("httpx.get", side_effect=httpx.ConnectError("offline")):
        assert TestClient(app).get("/api/books/1/cover").status_code == 502
