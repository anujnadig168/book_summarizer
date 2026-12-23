import re
from collections import Counter, defaultdict
from typing import Dict, List, NamedTuple, Optional, Tuple

_MALE = {"Mr", "Sir", "Lord", "Count", "Baron", "Prince", "King", "Uncle", "Father", "Monsieur"}
_FEMALE = {"Mrs", "Miss", "Lady", "Countess", "Princess", "Queen", "Aunt", "Madame", "Madam", "Mademoiselle"}
_NEUTRAL = {"Dr", "Doctor", "Professor", "Captain", "Colonel", "Major", "General", "Lieutenant", "Inspector"}
_TITLES = _MALE | _FEMALE | _NEUTRAL
# Only short forms that belong to one name
_NICKNAMES = {
    "Lizzy": "Elizabeth", "Lizzie": "Elizabeth", "Eliza": "Elizabeth", "Kitty": "Catherine", "Jack": "John",
    "Tom": "Thomas", "Will": "William", "Bill": "William", "Dick": "Richard", "Bob": "Robert", "Jim": "James",
    "Peggy": "Margaret", "Polly": "Mary", "Molly": "Mary", "Betsy": "Elizabeth", "Ned": "Edward", "Harry": "Henry",
}
_NOT_NAMES = {
    "I", "The", "A", "An", "And", "But", "He", "She", "It", "They", "We", "You", "His", "Her", "My", "Oh", "Yes", "No",
    "Then", "So", "There", "Here", "In", "On", "At", "To", "From", "With", "For", "By", "As", "If", "When", "Where",
    "While", "What", "Who", "Why", "How", "This", "That", "These", "Those", "Now", "Well", "Not", "Nor", "Or", "Yet",
    "Dear", "Poor", "Old", "Our", "Your", "Their", "Its", "After", "Before", "Still", "Perhaps", "Both", "Even", "Only",
    "God", "Heaven", "Christmas", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
    "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
    "December", "However", "English", "French", "German", "England", "London", "Chapter",
}
_PLACES = {
    "Abbey", "Bank", "Bar", "Bay", "Bridge", "Cape", "Castle", "Church", "Cliff", "Court", "Hall", "Hill", "House",
    "Inn", "Island", "Lane", "Lodge", "Ocean", "Park", "Parsonage", "Pass", "River", "Road", "Sea", "Square", "Street",
}
_BARE_TITLE_RE = re.compile(r"\b[Tt]he (Count|Countess|Baron|Prince|Princess|King|Queen|Professor|Doctor|Captain|Colonel|Major|General)\b(?! [A-Z])")
_NAME_RE = re.compile(
    r"\b(?:(?P<title>(?:Mr|Mrs|Dr)\b\.?|(?:" + "|".join(sorted(_TITLES, key=len, reverse=True)) + r")\b)[ \n]+)?"
    r"(?P<name>[A-Z][a-zà-ÿ]+(?:-[A-Z][a-zà-ÿ]+)?(?:[ \n]+(?!(?:Mr|Mrs|Miss|Dr|Doctor|Sir|Lady|Lord|Madame|Monsieur|Captain|Colonel|Professor)\b)"
    r"(?:(?:de|von|van|der|la)[ \n]+)*[A-Z][a-zà-ÿ]+(?:-[A-Z][a-zà-ÿ]+)?){0,2})"
)
_HE_RE = re.compile(r"\b(?:he|him|his|himself)\b", re.IGNORECASE)
_SHE_RE = re.compile(r"\b(?:she|her|hers|herself)\b", re.IGNORECASE)
_SENTENCE_START_RE = re.compile(r"(?:\A|[.!?:;…\n\"“”‘(—_])[ \t]*\Z")


class Mention(NamedTuple):
    chapter: int
    start: int
    title: str
    name: Tuple[str, ...]


class Character(NamedTuple):
    name: str
    mentions: List[Mention]


def find_characters(chapters: List[dict]) -> List[Character]:
    """Everyone, or everything, with a name in these chapters. The most mentioned come first.

    References that could be to several people, like "Miss Bennet" in a family of sisters, are
    left out rather than guessed.
    """
    mentions = _find_mentions(chapters)
    counts = Counter((m.title, m.name) for m in mentions)
    genders = _genders(chapters, mentions)
    owners = {reference: _owner(reference, counts, genders) for reference in counts}
    groups: Dict[tuple, List[Mention]] = defaultdict(list)
    for mention in mentions:
        if owner := owners[mention.title, mention.name]:
            groups[owner].append(mention)
    characters = [
        Character(_display_name(group), group) for group in groups.values()
        if any(m.title for m in group) or not any(word in _PLACES for m in group for word in m.name)
    ]
    return sorted(characters, key=lambda character: -len(character.mentions))


def _find_mentions(chapters: List[dict]) -> List[Mention]:
    found, sure = [], set()
    lower = Counter(re.findall(r"\b[a-z]+\b", "\n".join(chapter["text"] for chapter in chapters)))
    for number, chapter in enumerate(chapters, 1):
        text = chapter["text"]
        for match in _NAME_RE.finditer(text):
            title = (match["title"] or "").rstrip(".").replace("Doctor", "Dr")
            words = tuple(match["name"].split())
            starts = not title and bool(_SENTENCE_START_RE.search(text[max(0, match.start() - 4):match.start()]))
            if starts and len(words) > 1 and (words[0] in _NOT_NAMES or lower[words[0].lower()] > 1):
                words, starts = words[1:], False
                if len(words) > 1 and words[0] in _TITLES:  # "Then Count Dracula"
                    title, words = words[0], words[1:]
            if any(word in _NOT_NAMES for word in words) or (not title and words[0] in _TITLES):
                continue
            if not starts:
                sure.add(words)
            found.append(Mention(number, match.start(), title, words))
        found += [Mention(number, m.start(), m[1].replace("Doctor", "Dr"), ()) for m in _BARE_TITLE_RE.finditer(text)]
    # Words that only have a capital at the start of sentences, or mostly have none, are not names.
    capital = Counter(mention.name for mention in found)
    return [
        m for m in sorted(found)
        if m.title or (m.name in sure and (len(m.name) > 1 or lower[m.name[0].lower()] <= capital[m.name]))
    ]


def _genders(chapters: List[dict], mentions: List[Mention]) -> Dict[tuple, str]:
    """Whether full names, as (first name, surname), are mostly followed by "he" or by "she", if either"""
    he, she = Counter(), Counter()
    people = defaultdict(set)
    for mention in mentions:
        if len(mention.name) > 1:
            people[mention.name[0]].add((mention.name[0], mention.name[-1]))
    for mention in mentions:
        after = chapters[mention.chapter - 1]["text"][mention.start:mention.start + 150]
        for person in people[mention.name[0]] if mention.name else ():
            he[person] += len(_HE_RE.findall(after)) + 3 * (mention.title in _MALE)
            she[person] += len(_SHE_RE.findall(after)) + 3 * (mention.title in _FEMALE)
    return {
        person: "he" if he[person] > 1.5 * she[person] else "she" if she[person] > 1.5 * he[person] else ""
        for person in he
    }


def _owner(reference: Tuple[str, Tuple[str, ...]], counts: Counter, genders: Dict[tuple, str]) -> Optional[tuple]:
    """Which person a reference is to: (first name, surname), (title, surname) or (name,)"""
    title, words = reference
    totals = Counter()
    for (_, name), count in counts.items():
        totals[name] += count
    if not words:
        # "The Count" is the only count, or else unclear
        people = {name for t, name in counts if t == title and name}
        return _owner((title, people.pop()), counts, genders) if len(people) == 1 else None
    # Two words with capitals that occur only once are often a heading, unless both are names.
    surnames = {name[0] for t, name in counts if t and len(name) == 1}
    full = {
        (name[0], name[-1]) for name, count in totals.items()
        if len(name) > 1 and not _PLACES & {name[0], name[-1]} and (count > 1 or (totals[name[:1]] and name[-1] in surnames))
    }
    if len(words) > 1:
        return words[0], words[-1]
    word = words[0]
    formal = _NICKNAMES.get(word, word)
    by_first = [person for person in full if person[0] == formal]
    by_surname = [person for person in full if person[1] == word]
    titles = {t: count for (t, name), count in counts.items() if t and name == words}
    if title in ("", "Sir", "Lady", "Miss", "Aunt", "Uncle") and by_first:
        if title in ("Sir", "Lady"):  # "Lady Catherine" is not her namesake without a title
            by_first = [p for p in by_first if any(t == title and (n[0], n[-1]) == p for t, n in counts if len(n) > 1)]
        elif len(by_first) > 1:
            by_first = [max(by_first, key=lambda p: sum(c for (_, n), c in counts.items() if (n[:1] + n[-1:]) == p))]
        if by_first:
            return by_first[0]
    if title == "Miss" and by_surname:
        women = [person for person in by_surname if genders.get(person) != "he"]
        women = [person for person in women if genders.get(person) == "she"] or women
        return women[0] if len(women) == 1 else None
    if not title and titles:
        # A bare surname is usually a man's.
        title = max(titles, key=lambda t: (t not in _FEMALE, titles[t]))
    if title:
        # "Mr. Lorry" is Jarvis Lorry, if he is the only man with that surname.
        same_title = {(name[0], name[-1]) for t, name in counts if t == title and len(name) > 1}
        namesakes = [person for person in by_surname if genders.get(person) == "he" or person in same_title]
        return namesakes[0] if title not in _FEMALE and len(namesakes) == 1 else (title, word)
    if len(by_surname) == 1:
        return by_surname[0]  # "Rabbit" for "White Rabbit"
    if formal != word and any(name == (formal,) for _, name in counts):
        return (formal,)
    return (word,)


def _display_name(mentions: List[Mention]) -> str:
    """The most used form that tells most"""
    forms = Counter((m.title, m.name) for m in mentions if m.name)
    bare = sum(count for (title, _), count in forms.items() if not title)
    first_name = bare * 2 > len(mentions) and all(title in ("", "Miss") for title, _ in forms)
    # A full name that is hardly used is often something else, like "Parsee Ahab" in "the Parsee. Ahab said".
    common = {form for form in forms if len(form[1]) == 1 or forms[form] * 100 >= len(mentions)}
    title, name = max(common or forms, key=lambda form: (len(form[1]) > 1, bool(form[0]) != first_name, forms[form]))
    if sum(mention.title == title for mention in mentions) * 10 < len(mentions):
        title = ""  # "Mr. Queequeg", once
    if len(name) > 1 and title not in ("Sir", "Lady", "Lord", "Dr", "Count"):
        title = ""
    dot = "." if title in ("Mr", "Mrs", "Dr") else ""
    return " ".join(([title + dot] if title else []) + list(name))
