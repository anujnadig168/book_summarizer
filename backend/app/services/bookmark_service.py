"""Find and describe a reader's place in a book.

A place is a chapter number (from 1) and an offset into that chapter's text.
"""
import re
from collections import Counter, defaultdict
from typing import Dict, List, Tuple

MAX_MATCHES = 5
MIN_PHRASE_WORDS = 3
EXCERPT_CHARS = 450
SCENE_CHARS = 6000
WORDS_PER_MINUTE = 230

_WORD_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


class BadPlace(ValueError):
    """The requested place does not exist in the book."""


def find_phrase(book: dict, phrase: str) -> List[dict]:
    """Places right after the phrase. Ignores case and punctuation, and tolerates a few wrong words."""
    wanted = [word for word, _ in _words(phrase)]
    if len(wanted) < MIN_PHRASE_WORDS:
        raise BadPlace(f"Type at least {MIN_PHRASE_WORDS} words in a row")

    candidates: List[Tuple[int, int, int]] = []  # score, chapter number, end offset
    for number, chapter in enumerate(book["chapters"], 1):
        words = _words(chapter["text"])
        occurrences: Dict[str, List[int]] = defaultdict(list)
        for index, (word, _) in enumerate(words):
            occurrences[word].append(index)
        # Every matching word votes for where the phrase would have to start.
        votes = Counter(
            index - position for position, word in enumerate(wanted) for index in occurrences.get(word, ())
        )
        for start, count in votes.items():
            # A missing or extra word shifts the rest by one, so neighbours count too.
            score = count + votes[start - 1] + votes[start + 1] if count < len(wanted) else 2 * len(wanted)
            if count >= votes[start - 1] and count >= votes[start + 1]:
                last = min(max(start + len(wanted) - 1, 0), len(words) - 1)
                candidates.append((score, number, words[last][1]))

    exact = [c for c in candidates if c[0] == 2 * len(wanted)]
    if exact:
        best = exact
    else:
        close = [c for c in candidates if len(wanted) >= 4 and c[0] >= 0.7 * len(wanted)]
        top = max((c[0] for c in close), default=0)
        best = [c for c in close if c[0] == top]
    return [describe(book, number, offset) for _, number, offset in best[:MAX_MATCHES]]


def find_percent(book: dict, percent: float) -> dict:
    lengths = [len(chapter["text"]) for chapter in book["chapters"]]
    remaining = max(1, round(sum(lengths) * percent / 100))
    for number, length in enumerate(lengths, 1):
        if remaining <= length:
            # Finish the word, so that the text does not stop in the middle of it.
            text = book["chapters"][number - 1]["text"]
            end = re.compile(r"\s|$").search(text, remaining).start()
            return describe(book, number, end)
        remaining -= length
    return describe(book, len(lengths), lengths[-1])


def describe(book: dict, number: int, offset: int = None) -> dict:
    """Everything the reader needs to recognize a place. Offset None is the end of the chapter."""
    if not 1 <= number <= len(book["chapters"]):
        raise BadPlace(f"This book has {len(book['chapters'])} chapters")
    chapter = book["chapters"][number - 1]
    length = len(chapter["text"])
    offset = length if offset is None else offset
    if not 1 <= offset <= length:
        raise BadPlace("That place is outside the chapter")
    lengths = [len(c["text"]) for c in book["chapters"]]
    return {
        "chapter": number,
        "chapter_title": chapter["title"],
        "offset": offset,
        "finished_chapter": offset == length,
        "percent": round(100 * (sum(lengths[:number - 1]) + offset) / sum(lengths), 1),
        "minutes_left": _minutes(chapter["text"][offset:]),
        "excerpt": _tail(chapter["text"][:offset], EXCERPT_CHARS),
    }


def scene_before(book: dict, number: int, offset: int) -> str:
    """The text leading up to a place, reaching into the previous chapter when needed."""
    text = book["chapters"][number - 1]["text"][:offset]
    if len(text) < SCENE_CHARS / 3 and number > 1:
        text = book["chapters"][number - 2]["text"] + "\n\n" + text
    return _tail(text, SCENE_CHARS)


def _minutes(text: str) -> int:
    """How long it takes to read a text. Only an empty one takes no time at all."""
    words = len(text.split())
    return max(1, round(words / WORDS_PER_MINUTE)) if words else 0


def _tail(text: str, size: int) -> str:
    """The end of a text, starting at a sentence or at least at a word."""
    if len(text) <= size:
        return text.strip()
    tail = text[-size:]
    start = re.search(r"(?<=[.!?”\"])\s+|\n\n", tail[: size // 2]) or re.search(r"\s", tail)
    return tail[start.end():].strip() if start else tail


def _words(text: str) -> List[Tuple[str, int]]:
    """Normalized words with the offset where each one ends."""
    return [(m.group().replace("’", "'").casefold(), m.end()) for m in _WORD_RE.finditer(text)]
