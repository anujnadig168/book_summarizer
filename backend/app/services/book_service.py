from typing import Dict, List, Optional
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

import httpx

from app.core.config import GUTENBERG_URL
from app.services.cache import Cache
from app.services.catalogue_service import Catalogue
from app.services.chapter_service import (
    PARSER_VERSION,
    Chapter,
    chapters_from_epub,
    chapters_from_text,
)


class BookNotSupported(Exception):
    """The book has no text that can be summarized."""


class BookNotFound(Exception):
    """The catalogue has no such book."""


class BookService:
    """Service for retrieving books from Project Gutenberg"""

    @staticmethod
    def get_book_with_chapters(book_id: int, cache: Cache, catalogue: Catalogue) -> Dict:
        """Get {id, title, author, chapters: [{title, text}]}, downloading the book only once"""
        key = f"book:{PARSER_VERSION}:{book_id}"
        book = cache.get(key)
        if book is None:
            details = catalogue.get(book_id)
            if details is None:
                raise BookNotFound(f"There is no book {book_id}")
            authors = [author["name"] for author in details["authors"]]
            chapters = BookService._download_chapters(book_id)
            book = {
                "id": book_id,
                "title": details["title"],
                "author": ", ".join(authors) or "Unknown",
                "chapters": [{"title": chapter.title, "text": chapter.text} for chapter in chapters],
            }
            cache.set(key, book)
        return book

    @staticmethod
    def get_cover(book_id: int) -> Optional[bytes]:
        """The picture on the front of the book as a JPEG, or None if it has none"""
        return BookService._download(f"{GUTENBERG_URL}/cache/epub/{book_id}/pg{book_id}.cover.medium.jpg")

    @staticmethod
    def _download_chapters(book_id: int) -> List[Chapter]:
        chapters: List[Chapter] = []
        # The EPUB comes with a table of contents, which beats guessing from plain text.
        if epub := BookService._download(f"{GUTENBERG_URL}/ebooks/{book_id}.epub3.images"):
            try:
                chapters = chapters_from_epub(epub)
            except (BadZipFile, KeyError, ParseError, AttributeError):
                pass  # malformed EPUB
        if not chapters and (data := BookService._download(f"{GUTENBERG_URL}/ebooks/{book_id}.txt.utf-8")):
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("latin-1")
            chapters = chapters_from_text(text)
        if not chapters:
            raise BookNotSupported("This book has no readable text")
        return chapters

    @staticmethod
    def _download(url: str) -> Optional[bytes]:
        """The file, or None if the book does not come in this format"""
        response = httpx.get(url, timeout=60.0, follow_redirects=True)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.content
