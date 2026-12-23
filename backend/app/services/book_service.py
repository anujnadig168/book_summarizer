import time
from typing import Dict, List, Optional
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

import httpx

from app.core.config import GUTENBERG_API_URL
from app.services.cache import Cache
from app.services.chapter_service import (
    PARSER_VERSION,
    Chapter,
    chapters_from_epub,
    chapters_from_text,
)


CATALOGUE_SECONDS = 24 * 60 * 60


class BookNotSupported(Exception):
    """The book has no text that can be summarized."""


class BookService:
    """Service for retrieving books from Project Gutenberg"""

    @staticmethod
    def get_books(cache: Cache, search_query: Optional[str] = None, page: int = 1) -> Dict:
        """Fetch a page of books from Project Gutenberg, optionally filtered by a search term

        The catalogue can take 20 seconds or more to search, so results are kept for a day.
        """
        search = (search_query or "").strip().lower()
        key = f"catalogue:{page}:{search}"
        known = cache.get(key)
        if known and time.time() - known["at"] < CATALOGUE_SECONDS:
            return known["books"]

        params = {"page": page, **({"search": search} if search else {})}
        try:
            response = httpx.get(GUTENBERG_API_URL, params=params, timeout=45.0, follow_redirects=True)
            response.raise_for_status()
        except httpx.HTTPError:
            if known:
                return known["books"]  # old results beat none
            raise
        books = response.json()
        cache.set(key, {"at": time.time(), "books": books})
        return books

    @staticmethod
    def get_book_with_chapters(book_id: int, cache: Cache) -> Dict:
        """Get {id, title, author, chapters: [{title, text}]}, downloading the book only once"""
        key = f"book:{PARSER_VERSION}:{book_id}"
        book = cache.get(key)
        if book is None:
            # Gutendex redirects unless the URL ends with a slash
            details = httpx.get(f"{GUTENBERG_API_URL}{book_id}/", timeout=30.0, follow_redirects=True)
            details.raise_for_status()
            data = details.json()
            authors = [author["name"] for author in data.get("authors", [])]
            chapters = BookService._download_chapters(data.get("formats", {}))
            book = {
                "id": book_id,
                "title": data.get("title") or "Unknown",
                "author": ", ".join(authors) or "Unknown",
                "chapters": [{"title": chapter.title, "text": chapter.text} for chapter in chapters],
            }
            cache.set(key, book)
        return book

    @staticmethod
    def _download_chapters(formats: Dict[str, str]) -> List[Chapter]:
        def url_for(media_type: str) -> Optional[str]:
            return next(
                (url for name, url in formats.items() if name.startswith(media_type) and not url.endswith(".zip")),
                None,
            )

        chapters: List[Chapter] = []
        # The EPUB comes with a table of contents, which beats guessing from plain text.
        if epub_url := url_for("application/epub+zip"):
            try:
                chapters = chapters_from_epub(BookService._download(epub_url))
            except (BadZipFile, KeyError, ParseError, AttributeError):
                pass  # malformed EPUB
        if not chapters and (text_url := url_for("text/plain")):
            data = BookService._download(text_url)
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("latin-1")
            chapters = chapters_from_text(text)
        if not chapters:
            raise BookNotSupported("This book has no readable text")
        return chapters

    @staticmethod
    def _download(url: str) -> bytes:
        response = httpx.get(url, timeout=60.0, follow_redirects=True)
        response.raise_for_status()
        return response.content
