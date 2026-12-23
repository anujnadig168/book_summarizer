import re
import threading
from collections import defaultdict
from typing import Callable, Dict, Iterator, List

from app.services.bookmark_service import describe, scene_before
from app.services.card_service import CardMaker
from app.services.chapter_service import split_text
from app.services.event_service import EventChecker, dance_proposals, unsupported_events
from app.services.llm_service import LLMService
from app.services.name_service import NameChecker, without_sentences_naming

NOTES_TOKENS = 400
STORY_TOKENS = 400
SCENE_TOKENS = 500
PLACE_TOKENS = 200
# Room for the system prompt and instructions
PROMPT_TOKENS = 350
# Deliberately low (English averages about 4), so that chunks fit whatever the tokenizer.
BYTES_PER_TOKEN = 3
# Room for what came just before a passage, for its summary and its last words together
BEFORE_BYTES = 1500
# With less than this read of a chapter, there is nothing to summarize yet.
MIN_CHAPTER_CHARS = 400
# Where a scene takes place is often only said when the chapter begins.
CHAPTER_START_CHARS = 1500
# The last chapters are told in more detail. Those before them share at most this many paragraphs.
RECENT_CHAPTERS = 3
MAX_EARLIER_PARTS = 4

CHUNK_PROMPT = """Summarize this passage from "{title}" ({part}) in at most 150 words.
Cover what happens, who is involved, and what changes for them. Write plain prose, past tense, no introduction.
Be exact about who says and does what, and to whom. If the text does not make clear who it is, do not guess a name.
{before}
PASSAGE:
{text}"""

# Without it, small models guess who "he" or "I" is when a passage starts in the middle of a scene.
BEFORE_PROMPT = """The passage continues a scene. Use what came just before only to tell who is who, and do not summarize it.

JUST BEFORE:
{summary}
[...] {text}
"""

MERGE_PROMPT = """These are summaries of consecutive parts of "{title}", in order.
Combine them into one summary of at most 200 words. Keep the names and the order of events.
Write plain prose, past tense, no introduction.

SUMMARIES:
{text}"""

# The story is told in parts, each in its own request, so that a long beginning cannot use up the
# room for the end. Plain text, because small models lose the thread in long prose inside JSON.
PART_PROMPT = """A reader is returning to "{title}" by {author} after a few months and has forgotten the story.
Below are summaries of some of the chapters they have read, in order. {task}{known}
Write plain prose in past tense. No title, no headings, no lists, no introduction, no closing remarks.

SUMMARIES:
{text}"""

EARLIER_TASK = "Retell only the most important events, in order, in one paragraph of at most 100 words."
RECENT_TASK = (
    "These are the last chapters they read. Retell them in order, in two short paragraphs and at most "
    "180 words, ending with how things stand at the end of the last chapter."
)
KNOWN_NAMES = " The reader has just been reminded who these people are, so do not introduce them again: {names}."

SHORT_PROMPT = """A reader is returning to "{title}" by {author} after a few months and has forgotten the story.
Below is the story up to where they stopped.
In one paragraph of 3 or 4 sentences, tell them only what they need to continue: the main people, the main conflict, and how things stand now.
Write plain prose in past tense. No title, no headings, no lists, no introduction.

STORY:
{text}"""

SCENE_PROMPT = """This is the last part of "{title}" that a reader finished before putting the book down.
Describe the scene at the very END of the text, to help them remember it:
- "happening": what is going on and what was just said or done, in 2 or 3 sentences.
- "people": the characters present in that last scene (at most 5), each with their name as written in the text and, in under 15 words, what they are doing or feeling.

TEXT:
{text}"""

SCENE_SCHEMA = {
    "type": "object",
    "properties": {
        "happening": {"type": "string"},
        "people": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "note": {"type": "string"}},
                "required": ["name", "note"],
            },
        },
    },
    "required": ["happening", "people"],
}

# Asked separately, with the clue first. Otherwise small models name any place that is mentioned.
PLACE_PROMPT = """This is from "{title}". Say where the scene at the very END of the text takes place.
- "clue": copy a few exact words from the text (at most 12) that show where the characters are now. Being mentioned in conversation does not count.
- "setting": one short phrase naming that place, such as "In the kitchen at the farm". Say when only if the text says so.

{text}"""

PLACE_SCHEMA = {
    "type": "object",
    "properties": {
        "clue": {"type": "string", "maxLength": 200},
        "setting": {"type": "string", "maxLength": 120},
    },
    "required": ["clue", "setting"],
}

UNSUPPORTED_EVENTS = """

Your last answer had claims that are not in the text above. Do not repeat them:
{claims}"""
DANCE_HINT = "\nIn this passage, asking for someone's hand means asking them to dance. It is not a marriage proposal."

UNKNOWN_NAMES = "\n\nDo not use these names, because they are not in the text above: {names}."


class SummaryService:
    """Reminds a reader of a book up to their place: passages -> chapter summaries -> story so far.

    Every step is an LLM call that is cached, so reading on only costs what is new, and
    work that was interrupted picks up where it stopped.
    """

    _locks: Dict[int, threading.Lock] = defaultdict(threading.Lock)

    def __init__(self, llm: LLMService):
        self.llm = llm

    def welcome_back(self, book: dict, number: int, offset: int) -> Iterator[dict]:
        """Yield the parts of the "welcome back" screen as they become ready, quickest first."""
        yield {"type": "place", **describe(book, number, offset)}
        yield {"type": "scene", **self._once(book, self._describe_scene, book, number, offset)}

        read = [dict(chapter) for chapter in book["chapters"][:number]]
        read[-1]["text"] = read[-1]["text"][:offset]
        so_far = list(read)
        if len(read) > 1 and len(read[-1]["text"]) < MIN_CHAPTER_CHARS:
            read.pop()

        notes, summaries = [], []
        names = NameChecker(book["title"], book["author"])
        for index, chapter in enumerate(read, 1):
            yield {"type": "progress", "done": index - 1, "total": len(read)}
            summary = self._once(book, self._summarize_chapter, book, chapter, names)
            notes.append(f"{chapter['title']}:\n{summary}")
            summaries.append(summary)
            yield {"type": "chapter", "number": index, "title": chapter["title"], "summary": summary}
        yield {"type": "progress", "done": len(read), "total": len(read)}

        story: List[str] = []
        parts = _story_parts(notes)
        for index, part in enumerate(parts, 1):
            task = RECENT_TASK if index == len(parts) else EARLIER_TASK
            paragraphs = self._once(book, self._tell_part, book, part, task, story)
            story += paragraphs
            yield {"type": "paragraphs", "paragraphs": paragraphs}
        yield {"type": "story", "short": self._once(book, self._tell_short, book, story), "full": story}

        maker = CardMaker(self.llm)
        cards = maker.cards(book, so_far, summaries)
        while card := self._once(book, next, cards, None):
            yield {"type": "character", **card}
        yield {"type": "done"}

    def summarize_chapters(self, book: dict, last: int) -> Iterator[int]:
        """Do the chapter summaries that a recap needs ahead of time. Yields how many are done."""
        names = NameChecker(book["title"], book["author"])
        for number, chapter in enumerate(book["chapters"][:last], 1):
            self._once(book, self._summarize_chapter, book, chapter, names)
            yield number

    def _once(self, book: dict, step, *args):
        # One step per book at a time, so simultaneous readers share work instead of repeating it.
        # Not held between steps, because a reader who leaves would never release it.
        with self._locks[book["id"]]:
            return step(*args)

    def _describe_scene(self, book: dict, number: int, offset: int) -> dict:
        text = split_text(scene_before(book, number, offset), self._max_bytes(SCENE_TOKENS))[-1]
        scene = self.llm.generate(SCENE_PROMPT.format(title=book["title"], text=text), SCENE_TOKENS, SCENE_SCHEMA)
        names = NameChecker(book["title"], *(c["title"] + "\n" + c["text"] for c in book["chapters"][:number - 1]))
        names.add(book["chapters"][number - 1]["title"] + "\n" + book["chapters"][number - 1]["text"][:offset])
        happening, unknown = names.check(scene["happening"])
        scene["happening"] = without_sentences_naming(unknown, happening)
        for person in scene["people"]:
            person["name"], person["note"] = names.check(person["name"])[0], names.check(person["note"])[0]
        # Models may add characters they know from elsewhere, which could be a spoiler.
        words = set(re.findall(r"\w+", text))
        scene["people"] = [
            person for person in scene["people"]
            if any(word in words for word in re.findall(r"\w+", person["name"]) if word[0].isupper() and len(word) > 1
                   and word not in {"Mr", "Mrs", "Miss", "Dr", "The", "Sir", "Lady"})
        ][:5]
        return {"setting": self._find_setting(book, number, offset), **scene}

    def _find_setting(self, book: dict, number: int, offset: int) -> str:
        """Where the last scene takes place, or "" when the model cannot base it on the text"""
        limit = self._max_bytes(PLACE_TOKENS)
        chapter = book["chapters"][number - 1]["text"][:offset]
        end = scene_before(book, number, offset)
        text = f"TEXT:\n{split_text(end, limit)[-1]}"
        if len(chapter) > len(end) + CHAPTER_START_CHARS:
            start = split_text(chapter[:CHAPTER_START_CHARS], limit // 3)[0]
            end = split_text(end, limit - limit // 3)[-1]
            text = f"START OF THE CHAPTER:\n{start}\n\n[...]\n\nEND OF THE TEXT:\n{end}"
        answer = self.llm.generate(PLACE_PROMPT.format(title=book["title"], text=text), PLACE_TOKENS, PLACE_SCHEMA)
        # Only the start, because models copy too much and then get cut off at the maximum length.
        clue = " ".join(_plain(answer["clue"]).split()[:8])
        setting, unknown = NameChecker(text).check(answer["setting"].strip())
        return setting if clue and clue in _plain(text) and not unknown else ""

    def _tell_part(self, book: dict, notes: List[str], task: str, before: List[str]) -> List[str]:
        """Retell some chapters in paragraphs that follow the ones before"""
        text = self._condense(book, notes, STORY_TOKENS)
        introduced = [name for name, _ in NameChecker(*before).names.most_common(10)]
        known = KNOWN_NAMES.format(names=", ".join(introduced)) if introduced else ""
        events = EventChecker(text, *before)
        prompt = PART_PROMPT.format(title=book["title"], author=book["author"], task=task, known=known, text=text)
        answer = self._write(prompt, STORY_TOKENS, NameChecker(book["title"], book["author"], text, *before),
                             lambda answer: unsupported_events(answer, events))
        return [paragraph.strip() for paragraph in answer.split("\n") if paragraph.strip()]

    def _tell_short(self, book: dict, story: List[str]) -> str:
        text = self._condense(book, story, STORY_TOKENS)
        prompt = SHORT_PROMPT.format(title=book["title"], author=book["author"], text=text)
        return self._write(prompt, STORY_TOKENS, NameChecker(book["title"], book["author"], text),
                           lambda answer: unsupported_events(answer, EventChecker(text)))

    def _write(self, prompt: str, tokens: int, names: NameChecker, find_wrong: Callable[[str], Dict[str, str]] = lambda answer: {}, hint: str = "") -> str:
        """Generate prose in which every name and big event is in the text, trying a second time if one is not.

        find_wrong gives the sentences with an unsupported event, and what is wrong with each.
        """
        answer, unknown = names.check(self.llm.generate(prompt, tokens))
        wrong = find_wrong(answer)
        if unknown or wrong:
            retry = prompt
            if unknown:
                retry += UNKNOWN_NAMES.format(names=", ".join(unknown[:5]))
            if wrong:
                retry += UNSUPPORTED_EVENTS.format(claims="\n".join(f"- {claim}" for claim in wrong.values())) + hint
            answer, unknown = names.check(self.llm.generate(retry, tokens))
            kept = answer
            for sentence in find_wrong(answer):
                kept = kept.replace(sentence, "")
            answer = kept if kept.strip() else answer
        return without_sentences_naming(unknown, re.sub(r"  +", " ", answer).strip())

    def _summarize_chapter(self, book: dict, chapter: dict, names: NameChecker) -> str:
        """Summarize a chapter. The names must be those of the chapters before it, and get those of this one."""
        names.add(chapter["title"])
        notes: List[str] = []
        limit = self._max_bytes(NOTES_TOKENS)
        before_bytes = min(BEFORE_BYTES, limit // 3)
        passages = split_text(chapter["text"], limit - before_bytes)
        for number, passage in enumerate(passages, 1):
            names.add(passage)
            prompt = CHUNK_PROMPT.format(
                title=book["title"],
                # Without the number of parts, which would change as the reader moves on.
                part=f"{chapter['title']}, part {number}",
                before=BEFORE_PROMPT.format(
                    summary=_last(notes[-1], before_bytes * 2 // 3), text=_last(passages[number - 2], before_bytes // 3)
                ) if notes else "",
                text=passage,
            )
            notes.append(self._write(
                prompt, NOTES_TOKENS, names, lambda answer, text=passage: dance_proposals(answer, text), DANCE_HINT
            ))
        if len(notes) == 1:
            return notes[0]
        text = self._condense(book, notes, NOTES_TOKENS)
        return self._merge(book, text)

    def _merge(self, book: dict, text: str) -> str:
        names = NameChecker(book["title"], text)
        return self._write(MERGE_PROMPT.format(title=book["title"], text=text), NOTES_TOKENS, names,
                           lambda answer: unsupported_events(answer, EventChecker(text)))

    def _condense(self, book: dict, notes: List[str], answer_tokens: int) -> str:
        """Merge notes in groups until they fit in one prompt together.

        Groups are filled from the start of the book, so they stay the same (and cached)
        when the reader moves on to a later chapter.
        """
        while len("\n\n".join(notes).encode()) > self._max_bytes(answer_tokens):
            merged = []
            for group in self._full_groups(notes):
                text = "\n\n".join(group)
                merged.append(self._merge(book, text) if len(group) > 1 else text)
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


def _story_parts(notes: List[str]) -> List[List[str]]:
    """Divide chapters into the parts to tell the story in. The last part has the recent chapters.

    Parts are counted from the start of the book, so most stay the same (and cached) when the
    reader moves on. They get twice as long when there would be too many.
    """
    earlier, recent = notes[:-RECENT_CHAPTERS], notes[-RECENT_CHAPTERS:]
    size = RECENT_CHAPTERS
    while len(earlier) > size * MAX_EARLIER_PARTS:
        size *= 2
    return [earlier[start:start + size] for start in range(0, len(earlier), size)] + [recent]


def _last(text: str, max_bytes: int) -> str:
    """The end of a text, starting at a whole word"""
    if len(text.encode()) <= max_bytes:
        return text
    return text.encode()[-max_bytes:].decode(errors="ignore").partition(" ")[2]


def _plain(text: str) -> str:
    """Only the words, to compare quotations whatever their punctuation"""
    return " ".join(re.findall(r"\w+", text.lower()))
