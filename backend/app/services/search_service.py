from operator import mul
from typing import List, NamedTuple, Sequence

from app.services.chapter_service import split_text
from app.services.embedding_service import EmbeddingService

# A few paragraphs. Eight of them fit in one prompt together with the question and the answer.
PASSAGE_BYTES = 1200


class Passage(NamedTuple):
    chapter: int  # counted from 1
    start: int  # position in the text of the chapter
    text: str


class SearchService:
    """Finds the passages of a book that are closest in meaning to a question.

    Readers remember a book in their own words, so searching for the words of a question finds
    less. evals/check_search.py compares the two.
    """

    def __init__(self, embeddings: EmbeddingService):
        self.embeddings = embeddings

    def search(self, book: dict, number: int, offset: int, question: str) -> List[Passage]:
        """All passages before the bookmark, with the best first. The bookmark is a chapter and a position in it."""
        passages, vectors = [], []
        for chapter_number, chapter in enumerate(book["chapters"][:number], 1):
            text = chapter["text"][:offset] if chapter_number == number else chapter["text"]
            parts = split_passages(chapter_number, text)
            passages += parts
            vectors += self.embeddings.embed_texts(chapter["title"], [part.text for part in parts])
        return [passages[index] for index in closest(vectors, self.embeddings.embed_question(question))]


def split_passages(chapter: int, text: str) -> List[Passage]:
    passages = []
    position = 0
    for part in split_text(text, PASSAGE_BYTES):
        position = text.index(part, position)
        passages.append(Passage(chapter, position, part))
        position += len(part)
    return passages


def closest(vectors: Sequence[Sequence[float]], question: Sequence[float]) -> List[int]:
    """The indexes of embeddings, with the closest to the question first"""
    closeness = [sum(map(mul, vector, question)) for vector in vectors]
    return sorted(range(len(vectors)), key=lambda index: -closeness[index])
