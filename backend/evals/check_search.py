"""Measures how often different ways to search a book find the passages that answer a question.

Needs the embedding model (ollama pull embeddinggemma), and the language model for chapter
summaries that are not in the cache yet. The first run embeds the books, which takes about a
minute and a half. Run it from the backend directory:

    poetry run python -m evals.check_search [--show]

questions.json has the questions. "needs" lists the pieces of evidence that a question needs, and
for each piece some quotes of which one is enough. There can be other passages that answer a
question just as well, so also read what was found instead (--show). Questions without "needs"
have no answer before the bookmark. They are left out here, because a search always finds something.
"""
import argparse
import json
import os
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from typing import Dict, List, Sequence, Set

from app.services.book_service import BookService
from app.services.cache import Cache
from app.services.catalogue_service import Catalogue
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService
from app.services.name_service import NameChecker
from app.services.search_service import Passage, SearchService, closest
from app.services.summary_service import SummaryService

QUESTIONS_PATH = os.path.join(os.path.dirname(__file__), "questions.json")
# What fits in one prompt
PASSAGES = 8
# How many chapters could be read more closely for a question that needs several
CHAPTERS = 5
KINDS = ["who", "detail", "scene", "several"]
# How much a rank counts when rankings are merged. This is the usual value.
RANK_OFFSET = 60

# Words that say nothing about where in a book to look
COMMON_WORDS = set("""
a about after again all also am an and any anyone are as at be because been before being bit both but by can can't come
could did didn't do does doesn't doing don't down each ever for from get go going got had has hasn't have haven't
having he her here hers herself him himself his how i if in into is isn't it its itself just like me more most much my
no not of off on one or other our out over own part really s same scene she should so some someone something such than
that the their them themselves then there these they thing things this those through to too under until up very was
wasn't we were weren't what when where which while who whom whose why will with won't would you your
""".split())


def search_words(passages: Sequence[Passage], question: str) -> List[Passage]:
    """The passages that share words with a question, best first. Rare words count most."""
    words = [re.sub(r"'s$", "", word) for word in re.findall(r"[^\W_]+(?:'[^\W_]+)?", question.lower().replace("’", "'"))]
    query = " OR ".join(f'"{word}"' for word in dict.fromkeys(words) if word not in COMMON_WORDS)
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("CREATE VIRTUAL TABLE passage USING fts5 (text, tokenize = 'porter unicode61')")
        connection.executemany("INSERT INTO passage (rowid, text) VALUES (?, ?)", enumerate(p.text for p in passages))
        rows = connection.execute("SELECT rowid FROM passage WHERE passage MATCH ? ORDER BY rank, rowid", (query,))
        return [passages[row[0]] for row in rows]


def merge(*rankings: Sequence) -> list:
    """One ranking, with what is near the top of several rankings first"""
    scores: Dict[object, float] = defaultdict(float)
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] += 1 / (RANK_OFFSET + rank)
    return sorted(scores, key=lambda item: -scores[item])


def plain(text: str) -> str:
    return " ".join(text.replace("_", "").split())


def evidence(passages: List[Passage], needs: List[List[str]]) -> List[Set[Passage]]:
    """For each piece of evidence, the passages that have it"""
    texts = {passage: plain(passage.text) for passage in passages}
    found = [{p for p, text in texts.items() if any(plain(quote) in text for quote in quotes)} for quotes in needs]
    assert all(found), f"Not in any passage: {needs}"
    return found


def summarize(book: dict, last: int) -> List[str]:
    service = SummaryService(LLMService(Cache()))
    names = NameChecker(book["title"], book["author"])
    return [service._summarize_chapter(book, chapter, names) for chapter in book["chapters"][:last]]


def chapters_of(passages: Sequence[Passage]) -> List[int]:
    return list(dict.fromkeys(passage.chapter for passage in passages))


def print_table(title: str, columns: List[str], rows: Dict[str, List[int]]) -> None:
    print(f"\n{title:52}" + "".join(f"{column:>9}" for column in columns))
    for name, numbers in rows.items():
        print(f"{name:52}" + "".join(f"{number:>9}" for number in numbers))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--show", action="store_true", help="print the chapters of what was found for each question")
    args = parser.parse_args()
    with open(QUESTIONS_PATH, encoding="utf-8") as file:
        questions = [question for question in json.load(file) if question["needs"]]
    books = {id: BookService.get_book_with_chapters(id, Cache(), Catalogue()) for id in {q["book"] for q in questions}}
    embeddings = EmbeddingService(Cache())
    summaries = {
        id: [embeddings.embed_texts(chapter["title"], [summary])[0] for chapter, summary in zip(
            book["chapters"], summarize(book, max(q["bookmark"] for q in questions if q["book"] == id)))]
        for id, book in books.items()
    }

    found_by: Dict[str, List[int]] = defaultdict(lambda: [0] * (len(KINDS) + 1))
    chapters_by: Dict[str, List[int]] = defaultdict(lambda: [0, 0])
    for question in questions:
        book, last, text = books[question["book"]], question["bookmark"], question["question"]
        by_meaning = SearchService(embeddings).search(book, last, len(book["chapters"][last - 1]["text"]), text)
        by_words = search_words(sorted(by_meaning), text)
        by_summary = [i + 1 for i in closest(summaries[question["book"]][:last], embeddings.embed_question(text))]
        by_chapter = sorted(by_meaning, key=lambda passage: by_summary.index(passage.chapter))
        needed = evidence(by_meaning, question["needs"])
        if args.show:
            print(f"\n{question['book']}@{last} {question['kind']}: {text}")
        for method, ranking in {
            "passages by word": by_words,
            # Summaries only say which chapter. The passages are then the best of those chapters.
            "summaries by meaning": [p for p in by_meaning if p.chapter in by_summary[:CHAPTERS]],
            "passages by meaning (used by the app)": by_meaning,
            "passages by word and by meaning": merge(by_words, by_meaning),
            "all combined": merge(by_words, by_meaning, by_chapter),
        }.items():
            best = ranking[:PASSAGES]
            found = [any(passage in piece for passage in best) for piece in needed]
            found_by[method][KINDS.index(question["kind"])] += all(found)
            found_by[method][-1] += sum(found)
            if args.show:
                places = [f"{p.chapter}{'*' if any(p in piece for piece in needed) else ''}" for p in best]
                print(f"  {sum(found)}/{len(found)}  {method:40} {' '.join(places)}")
        if question["kind"] == "several":
            for method, chapters in {
                "passages by word": chapters_of(by_words),
                "summaries by meaning": by_summary,
                "passages by meaning": chapters_of(by_meaning),
            }.items():
                found = [any(passage.chapter in chapters[:CHAPTERS] for passage in piece) for piece in needed]
                chapters_by[method][0] += all(found)
                chapters_by[method][1] += sum(found)

    several = [question for question in questions if question["kind"] == "several"]
    totals = [*(sum(q["kind"] == kind for q in questions) for kind in KINDS), sum(len(q["needs"]) for q in questions)]
    print_table(f"Answered by the best {PASSAGES} passages", [*KINDS, "pieces"], {"(of)": totals, **found_by})
    print_table(f"Best {CHAPTERS} chapters for 'several'", ["complete", "pieces"],
                {"(of)": [len(several), sum(len(q["needs"]) for q in several)], **chapters_by})


if __name__ == "__main__":
    main()
