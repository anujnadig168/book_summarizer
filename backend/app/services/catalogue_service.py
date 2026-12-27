import csv
import gzip
import io
import logging
import os
import re
import sqlite3
import threading
import time
from contextlib import closing
from typing import Dict, Iterator, List, Optional, Tuple

import httpx

from app.core.config import CATALOGUE_DB_PATH, GUTENBERG_URL

logger = logging.getLogger(__name__)

PAGE_SIZE = 32
# Project Gutenberg updates its catalogue once a week.
MAX_AGE_SECONDS = 7 * 24 * 60 * 60
RETRY_SECONDS = 60 * 60
# Part of the file name, for when what is in the file changes
VERSION = 2

# How Project Gutenberg labels stories. Plays, poems, histories and collected works have other labels.
STORY_SHELVES = ("Category: Novels", "Category: Short Stories")

# "Austen, Jane, 1775-1817", "Homer, 751? BCE-651? BCE", "Sunzi, active 6th century B.C."
_DATES_RE = re.compile(r", (?:active |approximately |-)?(?:active |approximately )?\d{1,4}(?:st|nd|rd|th|\?|-|\b).*\Z")
_ROLE_RE = re.compile(r" \[([^]]*)\]\Z")


class CatalogueUnavailable(Exception):
    """There is no catalogue yet, and it could not be downloaded"""


class Catalogue:
    """Project Gutenberg's own catalogue, in a local file that can be searched without the internet.

    It is downloaded when it is needed first, and again in the background when it is a week old.
    """

    _lock = threading.Lock()
    _retry_at = 0.0

    def __init__(self, path: str = CATALOGUE_DB_PATH):
        root, extension = os.path.splitext(path)
        self.path = f"{root}-{VERSION}{extension}"

    def search(self, text: str = "", page: int = 1, stories: bool = False) -> Dict:
        """A page of books with all these words in the title or author. Popular books come first."""
        self.prepare()
        words = _normal(text).split()
        # The words are only letters and digits, so they cannot be mistaken for search syntax.
        conditions = ["id IN (SELECT rowid FROM words WHERE words MATCH ?)"] if words else []
        if stories:
            conditions.append("story")
        found = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = [" ".join(f'"{word}"*' for word in words)] if words else []
        name = " ".join(words)
        with closing(self._connect()) as connection:
            count = connection.execute(f"SELECT count(*) FROM books {found}", query).fetchone()[0]
            rows = connection.execute(
                f"SELECT id, title, authors FROM books {found} "
                "ORDER BY popularity IS NULL, popularity, (short_title = ? OR full_title = ?) DESC, "
                "short_title LIKE ? DESC, id LIMIT ? OFFSET ?",
                [*query, name, name, f"{name}%", PAGE_SIZE, (page - 1) * PAGE_SIZE],
            ).fetchall()
        return {"count": count, "results": [_book(*row) for row in rows]}

    def get(self, book_id: int) -> Optional[Dict]:
        self.prepare()
        with closing(self._connect()) as connection:
            row = connection.execute("SELECT id, title, authors FROM books WHERE id = ?", (book_id,)).fetchone()
        return _book(*row) if row else None

    def prepare(self) -> None:
        """Make sure that there is a catalogue, and start to update an old one"""
        try:
            age = time.time() - os.path.getmtime(self.path)
        except FileNotFoundError:
            with self._lock:
                if not os.path.exists(self.path):  # someone else may just have done it
                    self._download()
            return
        if age > MAX_AGE_SECONDS and time.time() > Catalogue._retry_at:
            Catalogue._retry_at = time.time() + RETRY_SECONDS
            threading.Thread(target=self._update, name="catalogue-update", daemon=True).start()

    def _update(self) -> None:
        with self._lock:
            try:
                self._download()
            except CatalogueUnavailable as e:
                logger.warning("The old catalogue stays in use: %s", e)

    def _download(self) -> None:
        try:
            response = httpx.get(f"{GUTENBERG_URL}/cache/epub/feeds/pg_catalog.csv.gz", timeout=60, follow_redirects=True)
            response.raise_for_status()
            books = list(_read(response.content))
        except (httpx.HTTPError, OSError, EOFError, KeyError, ValueError, csv.Error) as e:
            raise CatalogueUnavailable(f"The catalogue could not be downloaded: {e!r}") from e
        if not books:
            raise CatalogueUnavailable("The catalogue is empty")
        self._save(books, self._popular())

    def _popular(self) -> List[int]:
        """The most downloaded books of the last 30 days. Without them, the catalogue still works."""
        try:
            response = httpx.get(f"{GUTENBERG_URL}/browse/scores/top", timeout=20, follow_redirects=True)
            response.raise_for_status()
            _, _, section = response.text.partition('id="books-last30"')
            popular = [int(number) for number in re.findall(r'href="/ebooks/(\d+)"', section.partition("<h2")[0])]
            if popular:
                return popular
            logger.warning("The list of popular books has changed its format")
        except httpx.HTTPError as e:
            logger.warning("The list of popular books could not be downloaded: %r", e)
        if not os.path.exists(self.path):
            return []
        with closing(self._connect()) as connection:
            rows = connection.execute("SELECT id FROM books WHERE popularity IS NOT NULL ORDER BY popularity")
            return [row[0] for row in rows]

    def _save(self, books: List[Tuple[int, str, str, str, bool]], popular: List[int]) -> None:
        """Write a new file and then swap it in, so that a search never sees half a catalogue"""
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        new = f"{self.path}.{os.getpid()}.new"
        if os.path.exists(new):
            os.remove(new)
        ranks = {book_id: rank for rank, book_id in reversed(list(enumerate(popular, 1)))}
        try:
            with closing(sqlite3.connect(new)) as connection, connection:
                connection.execute(
                    "CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT, authors TEXT, "
                    "short_title TEXT, full_title TEXT, popularity INTEGER, story INTEGER)"
                )
                connection.execute("CREATE INDEX popular ON books (popularity)")
                connection.execute(
                    "CREATE VIRTUAL TABLE words USING fts5(text, content='', tokenize='unicode61 remove_diacritics 2')"
                )
                connection.executemany("INSERT INTO books VALUES (?, ?, ?, ?, ?, ?, ?)", (
                    (book_id, title, authors, _normal(re.split(r"[;:]\s", title)[0]), _normal(title),
                     ranks.get(book_id), story)
                    for book_id, title, authors, _, story in books
                ))
                connection.executemany("INSERT INTO words (rowid, text) VALUES (?, ?)", (
                    (book_id, _normal(f"{title} {people}")) for book_id, title, _, people, _ in books
                ))
            os.replace(new, self.path)
        finally:
            if os.path.exists(new):
                os.remove(new)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=30)


def _read(data: bytes) -> Iterator[Tuple[int, str, str, str, bool]]:
    """The books with text: id, title, authors separated by "; ", everyone who worked on it, and if it is a story"""
    with gzip.open(io.BytesIO(data), "rt", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if row["Type"] == "Text":
                title = ": ".join(line.strip() for line in row["Title"].splitlines() if line.strip())
                people = [person for person in row["Authors"].split("; ") if person]
                authors = [person for person in people if not _ROLE_RE.search(person)] or people[:1]
                names = [_DATES_RE.sub("", _ROLE_RE.sub("", person)) for person in authors]
                story = any(shelf in row["Bookshelves"] for shelf in STORY_SHELVES)
                yield int(row["Text#"]), title or "Unknown", "; ".join(names), row["Authors"], story


def _book(book_id: int, title: str, authors: str) -> Dict:
    return {"id": book_id, "title": title, "authors": [{"name": name} for name in authors.split("; ") if name]}


def _normal(text: str) -> str:
    """Only words, in lower case. "Alice's" and "Alices" are the same."""
    return " ".join(re.findall(r"[^\W_]+", re.sub(r"['’]", "", text).lower()))
