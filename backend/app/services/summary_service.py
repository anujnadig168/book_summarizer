import threading
from collections import defaultdict
from typing import Dict, List

from app.services.chapter_service import split_text
from app.services.llm_service import LLMService

NOTES_TOKENS = 400
RECAP_TOKENS = 700
# Room for the system prompt and instructions
PROMPT_TOKENS = 350
# Deliberately low (English averages about 4), so that chunks fit whatever the tokenizer.
BYTES_PER_TOKEN = 3

CHUNK_PROMPT = """Summarize this passage from "{title}" ({part}) in at most 200 words.
Cover what happens, who is involved, and what changes for them.

PASSAGE:
{text}"""

MERGE_PROMPT = """These are summaries of consecutive parts of "{title}", in order.
Combine them into one summary of at most 200 words. Keep the names and the order of events.

SUMMARIES:
{text}"""

RECAP_PROMPT = """These are summaries of "{title}" by {author}, in order, up to the point the reader has reached.
Write a recap for the reader with exactly these headings:
Key plot points:
Themes:
Character development:

SUMMARIES:
{text}"""


class SummaryService:
    """Summarizes a book up to a chapter: passages -> chapter summaries -> recap.

    Every step is an LLM call that is cached, so asking for a later chapter only pays for
    what is new, and a request that fails halfway picks up where it stopped.
    """

    _locks: Dict[int, threading.Lock] = defaultdict(threading.Lock)

    def __init__(self, llm: LLMService):
        self.llm = llm

    def summarize(self, book: dict, up_to_chapter: int) -> dict:
        # One request per book at a time, so simultaneous readers share work instead of repeating it.
        with self._locks[book["id"]]:
            chapters = [
                {"number": number, "title": chapter["title"], "summary": self._summarize_chapter(book, chapter)}
                for number, chapter in enumerate(book["chapters"][:up_to_chapter], 1)
            ]
            notes = [f"{chapter['title']}:\n{chapter['summary']}" for chapter in chapters]
            text = self._condense(book, notes, RECAP_TOKENS)
            recap = self.llm.generate(
                RECAP_PROMPT.format(title=book["title"], author=book["author"], text=text), RECAP_TOKENS
            )
        return {"summary": recap, "chapters": chapters}

    def _summarize_chapter(self, book: dict, chapter: dict) -> str:
        passages = split_text(chapter["text"], self._max_bytes(NOTES_TOKENS))
        notes = [
            self.llm.generate(
                CHUNK_PROMPT.format(
                    title=book["title"],
                    part=f"{chapter['title']}, part {number} of {len(passages)}",
                    text=passage,
                ),
                NOTES_TOKENS,
            )
            for number, passage in enumerate(passages, 1)
        ]
        if len(notes) == 1:
            return notes[0]
        text = self._condense(book, notes, NOTES_TOKENS)
        return self.llm.generate(MERGE_PROMPT.format(title=book["title"], text=text), NOTES_TOKENS)

    def _condense(self, book: dict, notes: List[str], answer_tokens: int) -> str:
        """Merge notes in groups until they fit in one prompt together.

        Groups are filled from the start of the book, so they stay the same (and cached)
        when the reader moves on to a later chapter.
        """
        while len("\n\n".join(notes).encode()) > self._max_bytes(answer_tokens):
            merged = []
            for group in self._full_groups(notes):
                text = "\n\n".join(group)
                merged.append(
                    self.llm.generate(MERGE_PROMPT.format(title=book["title"], text=text), NOTES_TOKENS)
                    if len(group) > 1 else text
                )
            if len(merged) == len(notes):
                raise RuntimeError("LLM_NUM_CTX is too small to combine the summaries of this book")
            notes = merged
        return "\n\n".join(notes)

    def _full_groups(self, notes: List[str]) -> List[List[str]]:
        limit = self._max_bytes(NOTES_TOKENS)
        groups: List[List[str]] = [[]]
        size = 0
        for note in notes:
            note_size = len(note.encode()) + 2
            if groups[-1] and size + note_size > limit:
                groups.append([])
                size = 0
            groups[-1].append(note)
            size += note_size
        return groups

    def _max_bytes(self, answer_tokens: int) -> int:
        tokens = self.llm.num_ctx - answer_tokens - PROMPT_TOKENS
        if tokens < 500:
            raise RuntimeError("LLM_NUM_CTX must be at least 1600")
        return tokens * BYTES_PER_TOKEN
