import re
from collections import Counter
from typing import Iterator, List, Optional, Tuple

_WORD_RE = re.compile(r"[^\W\d_]+")
_TITLE_RE = re.compile(r"\b(?:Mr|Mrs|Dr|St)\. ?\Z")
# What comes before a word that starts a sentence or a quotation, and has a capital for that reason
_START_RE = re.compile(r"(?:\A|[.!?:;…\n\"“”‘(])[ \t]*\Z")

_TITLES = {
    "Mr", "Mrs", "Miss", "Doctor", "Sir", "Lady", "Lord", "Captain", "Colonel", "Professor", "Aunt", "Uncle",
}


class NameChecker:
    """Checks the names in an answer against the words of the text it was written from.

    Small models misspell names, and may add ones they know from elsewhere, which could be
    spoilers. This cannot tell whether a name from the text is used correctly.
    """

    def __init__(self, *texts: str):
        self.words = set()
        self.names: Counter = Counter()
        for text in texts:
            self.add(text)

    def add(self, text: str) -> None:
        self.words.update(match.group().lower() for match in _WORD_RE.finditer(text))
        self.names.update(word for word, starts_sentence in _capitalized(text) if not starts_sentence)

    def check(self, answer: str) -> Tuple[str, List[str]]:
        """Correct misspelled names. Returns the answer and the names that are not in the text."""
        unknown = []
        for word, starts_sentence in dict.fromkeys(_capitalized(answer)):
            if self._knows(word):
                continue
            if name := self._closest(word):
                # Models tend to put a full stop after a name they broke off: "Miss Bingle. jokes"
                answer = re.sub(rf"\b{word}\b(?:\.(?= [a-z]))?", name, answer)
            elif not starts_sentence and word not in unknown:
                unknown.append(word)
        return answer, unknown

    def _knows(self, word: str) -> bool:
        word = word.lower()
        return word in self.words or (word.endswith("s") and word[:-1] in self.words)

    def _closest(self, word: str) -> Optional[str]:
        def is_misspelling(name: str) -> bool:
            if min(len(word), len(name)) < 5 or word[0] != name[0]:
                return False
            return _distance(word, name) <= (2 if word[:4] == name[:4] else 1)

        return max(filter(is_misspelling, self.names), key=self.names.__getitem__, default=None)


def without_sentences_naming(names: List[str], text: str) -> str:
    """Leave out the sentences with these names, unless nothing would be left"""
    if not names:
        return text
    pattern = re.compile(rf"\b(?:{'|'.join(map(re.escape, names))})\b")
    paragraphs = []
    for paragraph in text.split("\n"):
        sentences = re.split(r"(?<=[.!?”\"])(?<!Mr\.)(?<!Mrs\.)(?<!Dr\.)(?<!St\.) +", paragraph)
        paragraphs.append(" ".join(sentence for sentence in sentences if not pattern.search(sentence)))
    return "\n".join(paragraphs).strip() or text


def _capitalized(text: str) -> Iterator[Tuple[str, bool]]:
    """Capitalized words, and whether each one starts a sentence"""
    for match in _WORD_RE.finditer(text):
        word = match.group()
        if len(word) > 2 and word[0].isupper() and not word.isupper() and word not in _TITLES:
            before = text[max(0, match.start() - 8):match.start()]
            yield word, bool(_START_RE.search(before)) and not _TITLE_RE.search(before)


def _distance(a: str, b: str) -> int:
    """How many letters to add, remove or replace to turn one word into the other"""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (x != y))
    return row[-1]
