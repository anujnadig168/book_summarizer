"""Makes the recaps for the online demo, which has no backend and no model.

Each recap is saved as the list of parts that the API would have streamed. Uses the real model
and the usual cache. Run it from the backend directory:

    poetry run python -m demo.export [--again] [book ...]

Recaps that exist already are kept, unless --again is given. That makes new files after a change
to the code or a prompt. Answers that the model has already given still come from the cache.
"""
import argparse
import json
import os
import time
from itertools import islice

from app.services import bookmark_service
from app.services.book_service import BookService
from app.services.cache import Cache
from app.services.catalogue_service import Catalogue
from app.services.llm_service import LLMService
from app.services.summary_service import SummaryService

FOLDER = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "public", "demo")

# Book id, and the chapters that have a recap from the end of the chapter
# Only ones that were read and found good enough. The books are shown in this order.
BOOKMARKS = {
    1342: [5, 12, 20],
    36: [3, 9, 14, 19, 23],
    11: [7, 9, 11],
}

# What someone can try on their first visit, in the demo and in the app: bookmarks of one book with
# the scene before them. Each is a chapter and how far into it, or None for the end of the chapter.
EXAMPLE = 1342
EXAMPLE_PLACES = [(5, None), (12, None), (19, 6717), (20, None)]


def save(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # Written in one go at the end, so that a file is never half a recap
    with open(path + ".tmp", "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)


def recap_path(book_id: int, number: int) -> str:
    return os.path.join(FOLDER, str(book_id), f"{number}.json")


def write_lists(cache: Cache, catalogue: Catalogue) -> None:
    """The books and bookmarks to choose from, which are the ones that have a recap by now"""
    entries = []
    for book_id, numbers in BOOKMARKS.items():
        ready = [number for number in numbers if os.path.exists(recap_path(book_id, number))]
        if not ready:
            continue
        entries.append(catalogue.get(book_id))
        book = BookService.get_book_with_chapters(book_id, cache, catalogue)
        places = [bookmark_service.describe(book, number) for number in range(1, len(book["chapters"]) + 1)]
        save(os.path.join(FOLDER, str(book_id), "book.json"), {
            "id": book_id,
            "title": book["title"],
            "author": book["author"],
            "chapters": [
                {"number": place["chapter"], "title": place["chapter_title"], "percent": place["percent"]}
                for place in places
            ],
            "places": [places[number - 1] for number in ready],
        })
    save(os.path.join(FOLDER, "books.json"), entries)


def write_cover(book_id: int) -> None:
    """The website reads its colours from this copy, which it cannot do with a picture from another website"""
    path = os.path.join(FOLDER, str(book_id), "cover.jpg")
    if not os.path.exists(path) and (cover := BookService.get_cover(book_id)):
        with open(path, "wb") as file:
            file.write(cover)


def write_example(cache: Cache, catalogue: Catalogue) -> None:
    book = BookService.get_book_with_chapters(EXAMPLE, cache, catalogue)
    places = []
    for number, offset in EXAMPLE_PLACES:
        if offset is None:
            with open(recap_path(EXAMPLE, number), encoding="utf-8") as file:
                place, scene = json.load(file)[:2]
        else:
            place, scene = islice(SummaryService(LLMService(cache)).welcome_back(book, number, offset), 2)
        places.append({**place, "setting": scene["setting"], "happening": scene["happening"], "has_recap": offset is None})
        del places[-1]["type"]
    with open(os.path.join(FOLDER, str(EXAMPLE), "book.json"), encoding="utf-8") as file:
        details = json.load(file)
    save(os.path.join(FOLDER, "example.json"), {**details, "places": places})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("books", nargs="*", type=int, metavar="book", help="book ids, or all books of the demo")
    parser.add_argument("--again", action="store_true", help="make recaps again that exist already")
    args = parser.parse_args()
    if unknown := set(args.books) - set(BOOKMARKS):
        parser.error(f"not in the demo: {sorted(unknown)}")

    cache, catalogue = Cache(), Catalogue()
    write_lists(cache, catalogue)
    for book_id in BOOKMARKS:
        write_cover(book_id)
    for book_id in args.books or BOOKMARKS:
        book = BookService.get_book_with_chapters(book_id, cache, catalogue)
        for number in BOOKMARKS[book_id]:
            path = recap_path(book_id, number)
            if os.path.exists(path) and not args.again:
                continue
            start = time.monotonic()
            offset = len(book["chapters"][number - 1]["text"])
            save(path, list(SummaryService(LLMService(cache)).welcome_back(book, number, offset)))
            write_lists(cache, catalogue)
            print(f"{book['title']}, chapter {number}: {time.monotonic() - start:.0f}s", flush=True)
    write_example(cache, catalogue)


if __name__ == "__main__":
    main()
