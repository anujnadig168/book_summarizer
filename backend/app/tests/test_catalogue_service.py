import csv
import gzip
import io
import os
import time
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_catalogue
from app.main import app
from app.services.catalogue_service import MAX_AGE_SECONDS, PAGE_SIZE, Catalogue, CatalogueUnavailable

BOOKS = [
    (11, "Text", "Alice's Adventures in Wonderland", "Carroll, Lewis, 1832-1898; Tenniel, John, 1820-1914 [Illustrator]"),
    (20, "Text", "Tolstoy", "Rolland, Romain, 1866-1944"),
    (21, "Text", "Anna Karenina", "Tolstoy, Leo, graf, 1828-1910; Garnett, Constance, 1861-1946 [Translator]"),
    (22, "Text", "War and Peace", "Tolstoy, Leo, graf, 1828-1910"),
    (30, "Text", "Les Misérables\r\nTome I", "Hugo, Victor, 1802-1885"),
    (31, "Sound", "Les Misérables", "Hugo, Victor, 1802-1885"),
    (40, "Text", "The Art of War", "Sunzi, active 6th century B.C."),
    (41, "Text", "The Odyssey", "Homer, 751? BCE-651? BCE"),
    (42, "Text", "Letters", "Smith, Ann, 1900- [Editor]"),
    (43, "Text", "Anonymous Tales", ""),
]
SHELVES = {
    11: "Children's Literature; Category: Novels; Category: British Literature",
    20: "",
    22: "Category: Historical Novels; Category: Novels",
    43: "Category: Short Stories",
}
TOP = """<h2 id="books-last7">Week</h2><a href="/ebooks/11">Alice</a>
<h2 id="books-last30">Month</h2><a href="/ebooks/22">War</a><a href="/ebooks/21">Anna</a><h2 id="x">Authors</h2>
<a href="/ebooks/40">Art</a>"""


def feed(books):
    file = io.StringIO()
    writer = csv.writer(file)
    writer.writerow(["Text#", "Type", "Title", "Authors", "Bookshelves"])
    writer.writerows([*book, SHELVES.get(book[0], "Category: Poetry")] for book in books)
    return gzip.compress(file.getvalue().encode())


def site(books=BOOKS, top=TOP):
    """Stands in for gutenberg.org. An exception in place of a page is raised."""
    def get(url, **_):
        page = top if "scores" in url else books
        if isinstance(page, Exception):
            raise page
        return MagicMock(text=top, content=feed(page) if isinstance(page, list) else page)
    return patch("httpx.get", side_effect=get)


@pytest.fixture
def catalogue(tmp_path, monkeypatch):
    monkeypatch.setattr(Catalogue, "_retry_at", 0)
    return Catalogue(str(tmp_path / "data" / "catalogue.db"))


def ids(result):
    return [book["id"] for book in result["results"]]


def make_old(catalogue):
    old = time.time() - MAX_AGE_SECONDS - 10
    os.utime(catalogue.path, (old, old))


def wait_until(condition):
    end = time.time() + 5
    while not condition():
        assert time.time() < end
        time.sleep(0.01)


@pytest.mark.parametrize("search, expected", [
    ("alice's", [11]), ("ALICES wonder", [11]), ("tenniel", [11]), ("miserables hugo", [30]),
    ("tolstoy", [22, 21, 20]),  # popular books first
    ("animal farm", []), ('"; DROP TABLE books --', []), ("wonderland* OR odyssey", []), ("时", []),
])
def test_search(catalogue, search, expected):
    with site():
        assert ids(catalogue.search(search)) == expected


def test_only_stories(catalogue):
    with site():
        result = catalogue.search(stories=True)
        assert ids(result) == [22, 11, 43] and result["count"] == 3
        assert ids(catalogue.search("tolstoy", stories=True)) == [22]


def test_books_are_shown_without_dates_and_helpers(catalogue):
    with site():
        assert catalogue.get(21) == {"id": 21, "title": "Anna Karenina", "authors": [{"name": "Tolstoy, Leo, graf"}]}
        assert catalogue.get(30)["title"] == "Les Misérables: Tome I"
        authors = [catalogue.get(number)["authors"] for number in (40, 41, 42, 43)]
        assert authors == [[{"name": "Sunzi"}], [{"name": "Homer"}], [{"name": "Smith, Ann"}], []]
        assert catalogue.get(31) is None  # an audiobook


def test_pages(catalogue):
    with site([(n, "Text", f"Book {n}", "") for n in range(1, PAGE_SIZE + 4)]):
        assert catalogue.search("book", 1)["count"] == PAGE_SIZE + 3
        assert ids(catalogue.search("book", 2)) == [PAGE_SIZE + 1, PAGE_SIZE + 2, PAGE_SIZE + 3]
        assert ids(catalogue.search("", 3)) == []


def test_downloaded_once_and_then_works_offline(catalogue):
    with site() as get:
        catalogue.search("alice")
        catalogue.search("homer")
        assert get.call_count == 2  # the catalogue and the popular books
    with patch("httpx.get", side_effect=httpx.ConnectError("offline")):
        assert ids(catalogue.search("homer")) == [41]


def test_old_catalogue_is_updated_in_the_background(catalogue):
    with site():
        catalogue.search()
    make_old(catalogue)
    with site([*BOOKS, (50, "Text", "New Book", "")], top=httpx.ReadTimeout("slow")):
        assert ids(catalogue.search("new book")) == []  # not held up by the update
        wait_until(lambda: ids(catalogue.search("new book")) == [50])
    assert ids(catalogue.search())[:2] == [22, 21]  # still knows what is popular


def test_failed_update_keeps_the_old_catalogue(catalogue):
    with site():
        catalogue.search()
    make_old(catalogue)
    with site(b"not a gzip file") as get:
        assert ids(catalogue.search("homer")) == [41]
        wait_until(lambda: get.call_count == 1 and not Catalogue._lock.locked())
        catalogue.search("homer")
        assert get.call_count == 1  # not again at every search
    assert os.listdir(os.path.dirname(catalogue.path)) == [os.path.basename(catalogue.path)]


def test_no_catalogue_is_explained(catalogue):
    app.dependency_overrides[get_catalogue] = lambda: catalogue
    try:
        with site(httpx.ConnectError("offline")):
            with pytest.raises(CatalogueUnavailable):
                catalogue.search("homer")
            reply = TestClient(app).get("/api/books?search=homer")
        assert reply.status_code == 502 and "internet connection" in reply.json()["detail"]
        with site():
            assert TestClient(app).get("/api/books?search=homer").json()["count"] == 1
            assert TestClient(app).get("/api/books/999").status_code == 404
    finally:
        app.dependency_overrides.clear()
