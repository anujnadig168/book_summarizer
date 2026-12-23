"""Measures how often chapter summaries get known facts right and wrong.

Uses the real model, so it takes a few minutes. Run it before and after changing a prompt or
the model, from the backend directory:

    poetry run python -m evals.check_facts [--show] [--runs 2] [book:chapter ...]

The facts are regular expressions for one sentence, in facts.json. They only notice the
mistakes they describe, so also read the summaries (--show).
"""
import argparse
import json
import os
import re
import tempfile
from typing import List

from app.services.book_service import BookService
from app.services.cache import Cache
from app.services.catalogue_service import Catalogue
from app.services.llm_service import LLMService
from app.services.name_service import NameChecker
from app.services.summary_service import SummaryService

FACTS_PATH = os.path.join(os.path.dirname(__file__), "facts.json")


def matches(pattern: str, summary: str) -> List[str]:
    """The sentences that match"""
    text = re.sub(r"\b(Mrs?|Dr)\.", r"\1", summary).replace("'", "’")
    return [s for s in re.split(r"(?<=[.!?])[”\"]?\s+", text) if re.search(pattern, s)]


def summarize(book: dict, number: int, llm: LLMService) -> str:
    chapters = book["chapters"]
    names = NameChecker(book["title"], book["author"], *(c["title"] + "\n" + c["text"] for c in chapters[:number - 1]))
    return SummaryService(llm)._summarize_chapter(book, chapters[number - 1], names)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("chapters", nargs="*", help="for example 1342:19 (default: all)")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--show", action="store_true", help="print the summaries")
    args = parser.parse_args()
    with open(FACTS_PATH, encoding="utf-8") as file:
        facts = json.load(file)

    found = expected = mistakes = 0
    for run in range(args.runs):
        # Every run starts with an empty cache, so that the model really answers again.
        with tempfile.TemporaryDirectory() as folder:
            llm = LLMService(Cache(os.path.join(folder, "cache.db")))
            for book_id, chapters in facts.items():
                book = BookService.get_book_with_chapters(int(book_id), Cache(), Catalogue())
                for number, fact in chapters.items():
                    if args.chapters and f"{book_id}:{number}" not in args.chapters:
                        continue
                    summary = summarize(book, int(number), llm)
                    missing = [p for p in fact["right"] if not matches(p, summary)]
                    wrong = [s for p in fact["wrong"] for s in matches(p, summary)]
                    expected += len(fact["right"])
                    found += len(fact["right"]) - len(missing)
                    mistakes += len(wrong)
                    print(f"{book_id}:{number} run {run + 1}: {len(missing)} missing, {len(wrong)} wrong", flush=True)
                    for text in [f"  missing: {p}" for p in missing] + [f"  wrong: {s}" for s in wrong]:
                        print(text)
                    if args.show:
                        print(f"  {summary}\n")
    print(f"Facts found: {found} of {expected}. Mistakes: {mistakes}.")


if __name__ == "__main__":
    main()
