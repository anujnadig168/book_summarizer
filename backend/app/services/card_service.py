import re
from typing import Iterator, List, Tuple

from app.services.character_service import Character, Mention, find_characters
from app.services.event_service import EventChecker, unsupported_events
from app.services.llm_service import LLMService
from app.services.name_service import NameChecker
from app.services.relation_service import RelationChecker, sentences, without_birth_order

MAX_CARDS = 10
# Names to choose from, because some turn out to be places
MAX_CANDIDATES = 24
MIN_MENTIONS = 3
MAX_EVIDENCE = 10
# Shorter ones, like "Oh, Mr. Collins!", remind nobody of anything.
MIN_SENTENCE_WORDS = 6
MAX_SENTENCE_CHARS = 280
PEOPLE_TOKENS = 400
ROLE_TOKENS = 120
# Room for the system prompt and instructions, and a low estimate as in the summary service
PROMPT_TOKENS = 450
BYTES_PER_TOKEN = 3
# Lines about how things stand now, which are not left out when there is too much
LAST_LINES = 8

# A sentence with one of these near a name often says who someone is.
_ROLES = (
    "father mother sister brother son daughter wife husband aunt uncle cousin nephew niece friend widow widower "
    "clergyman servant maid housekeeper governess nurse doctor lawyer solicitor clerk banker officer captain colonel "
    "soldier sailor neighbour neighbor master mistress steward heir heiress landlord landlady king queen count "
    "engaged married marry fiancé fiancée betrothed parent child children orphan guardian ward teacher patient"
).split()
_ROLE_RE = re.compile(rf"\b(?:{'|'.join(_ROLES)})(?:s|es)?\b", re.IGNORECASE)
_SENTENCE_END_RE = re.compile(r"(?<!\bMr)(?<!\bMrs)(?<!\bDr)(?<!\bSt)(?<!\bMR)(?<!\bMRS)(?<!\bDR)[.!?][”\"’]?(?=\s)|\n\s*\n")

PEOPLE_PROMPT = """Which of these names from "{title}" are people or characters, and not places, groups or things?

{names}"""

# Examples of important events are left out on purpose: small models then claim that they happened.
ROLE_PROMPT = """A reader is returning to "{title}" after a few months and has forgotten who {name} is.
Below are sentences from the book that mention {name}, and what the summaries of the chapters say about {name}, in order.
Jog their memory in 2 or 3 short sentences, at most 50 words together:
1. Who {name} is: their position or work, and their tie to the main people.
2. The one or two things {name} did, or that happened to them, that changed most for them or for others. Pass over small things such as meals, dances and visits.
Only facts that are written below, and nothing you know from elsewhere, because it could spoil the book. No remarks about character, importance or "the story".
Give a family tie only if it is written below. People with different surnames are not brother or sister. Do not give ages, or say who is older or younger.
Write about {name}, not about the others. Plain prose, past tense, no headings, no numbers, no introduction.

FROM THE BOOK:
{quotes}

FROM THE CHAPTER SUMMARIES:
{notes}"""

UNSUPPORTED = "\n\nLeave out these claims, because the text above does not support them:\n{claims}"


class CardMaker:
    """Reminds a reader who the characters are, and what part they have played so far.

    The model writes this from the sentences that mention them, in the book and in the chapter
    summaries. Names and family ties that the text does not support are left out.
    """

    def __init__(self, llm: LLMService):
        self.llm = llm

    def people(self, title: str, chapters: List[dict]) -> List[Character]:
        """The main characters. The chapters must stop where the reader stopped, here and for the cards."""
        names = {c.name: c for c in reversed(find_characters(chapters)) if len(c.mentions) >= MIN_MENTIONS}
        found = list(reversed(names.values()))[:MAX_CANDIDATES]
        # With a title like "Mr.", there is nothing to ask.
        unsure = [c for c in found if not any(m.title for m in c.mentions)]
        people = {c.name for c in found} - {c.name for c in unsure}
        if unsure:
            names = "\n".join(f'- {c.name}: "{_evidence(chapters, c)[0]["text"]}"' for c in unsure)
            item = {"type": "string", "enum": [c.name for c in unsure]}
            schema = {
                "type": "object",
                "properties": {"people": {"type": "array", "items": item, "maxItems": len(unsure)}},
                "required": ["people"],
            }
            answer = self.llm.generate(PEOPLE_PROMPT.format(title=title, names=names), PEOPLE_TOKENS, schema)
            people.update(answer["people"])
        return [c for c in found if c.name in people][:MAX_CARDS]

    def cards(self, book: dict, chapters: List[dict], notes: List[str]) -> Iterator[dict]:
        """A card for each main character, given the chapters that were read and their summaries"""
        # Together, so that a name means the same person in both
        everything = chapters + [{"text": note} for note in notes]
        known = find_characters(everything)
        relations = RelationChecker([chapter["text"] for chapter in chapters], known)
        names = NameChecker(book["title"], *(chapter["text"] for chapter in chapters))
        for character in self.people(book["title"], chapters):
            own = {(m.chapter, m.start) for m in character.mentions}
            same = max(known, key=lambda other: sum((m.chapter, m.start) in own for m in other.mentions))
            about = _about(everything, [m for m in same.mentions if m.chapter > len(chapters)], len(chapters))
            yield {
                "name": character.name,
                "chapters": sorted({mention.chapter for mention in character.mentions}),
                "about": self._describe(book["title"], chapters, character, about, names, relations),
            }

    def _describe(self, title: str, chapters: List[dict], character: Character, notes: List[str],
                  names: NameChecker, relations: RelationChecker) -> str:
        quotes = [f"- {quote['text']}" for quote in _evidence(chapters, character)]
        last = f"- {_last_seen(chapters, character)['text']}"
        if last not in quotes:
            quotes.append(last)
        limit = (self.llm.num_ctx - ROLE_TOKENS - PROMPT_TOKENS) * BYTES_PER_TOKEN
        quotes = _fit(quotes, limit // 2)
        notes = _fit(notes, limit - sum(len(quote.encode()) + 1 for quote in quotes))
        prompt = ROLE_PROMPT.format(
            title=title, name=character.name, quotes="\n".join(quotes), notes="\n".join(notes) or "Nothing yet."
        )
        events = EventChecker(*quotes, *notes)
        answer, wrong = self._check(self.llm.generate(prompt, ROLE_TOKENS), character, names, relations, events)
        if wrong:
            claims = "\n".join(f"- {problem}" for problem in dict.fromkeys(wrong.values()))
            retry = self.llm.generate(prompt + UNSUPPORTED.format(claims=claims), ROLE_TOKENS)
            answer, wrong = self._check(retry, character, names, relations, events)
        about = " ".join(sentence for sentence in sentences(answer) if sentence not in wrong).strip()
        # The sentence that said who "she" is may be gone.
        return re.sub(r"\A(?:He|She|They)\b", character.name, about)

    @staticmethod
    def _check(answer: str, character: Character, names: NameChecker, relations: RelationChecker,
               events: EventChecker):
        """The answer with names corrected, and what is wrong with the sentences that the text does not support"""
        answer, unknown = names.check(without_birth_order(answer))
        wrong = unsupported_events(answer, events)
        for sentence in sentences(answer):
            problem = next((f'"{name}"' for name in unknown if name in sentence), "")
            if problem := problem or relations.problem(sentence, character):
                wrong[sentence] = problem
        return answer, wrong


def _about(chapters: List[dict], mentions: List[Mention], before: int) -> List[str]:
    """What the summaries say about someone, by chapter. They come after this many chapters of the book."""
    lines, done = [], (0, 0)
    for mention in mentions:
        if (mention.chapter, mention.start) >= done:
            text = chapters[mention.chapter - 1]["text"]
            start, end = _sentence_span(text, mention.start)
            lines.append(f"Chapter {mention.chapter - before}: {' '.join(text[start:end].split())}")
            done = mention.chapter, end
    return lines


def _fit(lines: List[str], max_bytes: int) -> List[str]:
    """Leave out lines, spread evenly, until they fit. The last ones stay, for how things stand now."""
    lines = list(lines)
    while len(lines) > 1 and (size := sum(len(line.encode()) + 1 for line in lines)) > max_bytes:
        earlier = max(1, len(lines) - LAST_LINES)
        remove = min(earlier, max(1, len(lines) * (size - max_bytes) // size))
        gone = {(2 * n + 1) * earlier // (2 * remove) for n in range(remove)}
        lines = [line for number, line in enumerate(lines) if number not in gone]
    return lines


def _evidence(chapters: List[dict], character: Character) -> List[dict]:
    """The first sentences about someone, and the next ones that may say who they are.

    They start from the beginning of the book, so they stay the same (and the answer cached)
    when the reader moves on.
    """
    found: List[dict] = []
    done = (0, 0)
    for mention in character.mentions:
        if (mention.chapter, mention.start) < done:
            continue  # Mentioned twice in one sentence
        text = chapters[mention.chapter - 1]["text"]
        near = _ROLE_RE.search(text[max(0, mention.start - 80):mention.start + 100])
        if len(found) < 2 or near:
            quote = _quote(chapters, mention)
            if len(quote["text"].split()) >= MIN_SENTENCE_WORDS:
                found.append(quote)
                done = mention.chapter, _sentence_span(text, mention.start)[1]
        if len(found) == MAX_EVIDENCE:
            break
    return found or [_last_seen(chapters, character)]


def _last_seen(chapters: List[dict], character: Character) -> dict:
    """The last sentence about someone that is long enough to say something"""
    quotes = (_quote(chapters, mention) for mention in reversed(character.mentions))
    long_enough = (quote for quote in quotes if len(quote["text"].split()) >= MIN_SENTENCE_WORDS)
    return next(long_enough, None) or _quote(chapters, character.mentions[-1])


def _sentence_span(text: str, position: int) -> Tuple[int, int]:
    before = max(0, position - 1000)
    start = max((match.end() for match in _SENTENCE_END_RE.finditer(text, before, position)), default=before)
    end = _SENTENCE_END_RE.search(text, position)
    return start, end.end() if end else len(text)


def _quote(chapters: List[dict], mention: Mention) -> dict:
    """The sentence with a mention, shortened around it when it is long"""
    text, position = chapters[mention.chapter - 1]["text"], mention.start
    start, end = _sentence_span(text, position)
    before = after = ""
    if end - start > MAX_SENTENCE_CHARS and position - start > MAX_SENTENCE_CHARS // 2:
        start = text.find(" ", position - MAX_SENTENCE_CHARS // 2) + 1
        before = "… "
    if end - start > MAX_SENTENCE_CHARS:
        end = text.rfind(" ", position, start + MAX_SENTENCE_CHARS)
        after = " …"
    sentence = " ".join(text[start:end].split())
    # Speech often starts or ends in another sentence.
    if "”" in sentence and not 0 <= sentence.find("“") < sentence.find("”"):
        sentence = "“" + sentence
    if sentence.rfind("“") > sentence.rfind("”"):
        after += "”"
    return {"chapter": mention.chapter, "text": before + sentence + after}
