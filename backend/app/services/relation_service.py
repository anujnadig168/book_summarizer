import re
from typing import Dict, List, Optional

from app.services.character_service import Character

_SIBLINGS = {"sister", "brother", "sibling"}
# A sentence that has one word of a group supports the others: "her daughters" makes her a mother.
_GROUPS = [
    _SIBLINGS, {"mother", "father", "parent", "son", "daughter", "child"}, {"husband", "wife", "widow", "married"},
    {"aunt", "uncle", "nephew", "niece"}, {"cousin"}, {"friend"}, {"engaged", "betrothed", "fiancé", "fiancée"},
    {"servant", "maid", "housekeeper", "governess", "steward", "master", "mistress", "employer"},
]
_WORDS = {word: group for group in _GROUPS for word in group}
_WORDS["children"] = _WORDS["child"]
_ROLE = rf"(?P<role>{'|'.join(sorted(_WORDS, key=len, reverse=True))})s?"
_NAME = r"(?P<name>(?:Mr\. and )?(?:(?:(?:Mr|Mrs|Dr)\.|Miss|Sir|Lady|Lord|Captain|Colonel) )?(?!(?:Mr|Mrs|Dr|Miss|Sir|Lady)\b)[A-Z][\w-]+(?: (?:de |von |van )?[A-Z][\w-]+)*)"
_CLAIM_RES = [
    re.compile(rf"\b{_ROLE} (?:of|to|with) (?:the |a man named |a woman named )?{_NAME}"),  # sister of Mr. Darcy
    re.compile(rf"\b{_NAME}['’]s? (?:[a-z-]+ ){{0,2}}{_ROLE}\b"),  # Mr. Darcy's younger sister
    re.compile(rf"\b(?:his|her|their) (?:[a-z-]+ ){{0,2}}{_ROLE},? {_NAME}"),  # her sister Jane
]
_VAGUE_SIBLING_RE = re.compile(r"\b(?:sister|brother) (?:of|to) an? ")
# Before a role that is the character's own: "She was the younger sister of"
_IS_RE = re.compile(r"(?:\b(?:is|was|as|and)|,) (?:also |both )?(?:the |a |an )?(?:[a-z-]+ ){0,2}\Z")
_AGE_RE = re.compile(r"\b(?:younger|youngest|older|oldest|elder|eldest|first|second|third) (?=(?:sister|brother|daughter|son)s?\b)")
_ROLE_RE = re.compile(rf"\b{_ROLE}\b", re.IGNORECASE)
_TITLES = {"Mr", "Mrs", "Dr", "Miss", "Sir", "Lady", "Lord", "Captain", "Colonel"}
_SENTENCE_RE = re.compile(r"(?<=[.!?”\"])(?<!Mr\.)(?<!Mrs\.)(?<!Dr\.)(?<!St\.)\s+")


def sentences(text: str) -> List[str]:
    return _SENTENCE_RE.split(text)


def without_birth_order(text: str) -> str:
    """Leave out who is older or younger, which small models mostly guess"""
    text = re.sub(r"\bthe (?:youngest|oldest|eldest) of (?=(?:the|their|his|her|five)\b)", "one of ", text)
    return _AGE_RE.sub("", text)


class RelationChecker:
    """Finds claims about who is related to whom that the text does not support.

    Small models mix these up, also when asked to check them. This only notices ties to someone
    with a name. A tie counts as supported when one sentence of the text has both people and
    such a tie, which does not prove that it is between those two.
    """

    def __init__(self, texts: List[str], characters: List[Character]):
        self.sentences = [
            (sentence, {match["role"].lower() for match in _ROLE_RE.finditer(sentence)})
            for text in texts for sentence in sentences(text)
        ]
        self.sentences = [(sentence, roles) for sentence, roles in self.sentences if roles]
        self.surnames: Dict[str, Optional[str]] = {}
        for character in characters:
            for mention in character.mentions:
                if len(mention.name) > 1:
                    self.surnames.setdefault(mention.name[0], mention.name[-1])

    def problem(self, sentence: str, character: Character) -> str:
        """What a sentence about a character claims without support, or "" """
        if match := _VAGUE_SIBLING_RE.search(sentence):
            return f'"{match.group().strip()}" someone without a name'
        own = {word for mention in character.mentions for word in mention.name}
        for pattern in _CLAIM_RES:
            for claim in pattern.finditer(sentence):
                group = _WORDS[claim["role"]]
                about_them = _IS_RE.search(sentence[:claim.start()]) or pattern is _CLAIM_RES[2]
                if group is _SIBLINGS and about_them and self._different_families(character, claim["name"]):
                    return f'{character.name} is not the {claim["role"]} of {claim["name"]}'
                other = _name_words(claim["name"])
                rest = sentence[:claim.start("name")] + sentence[claim.end("name"):]
                people = (own | _name_words(rest)) - other
                family = {self.surnames.get(word, word) for word in other}
                if group is not _SIBLINGS and own & family:
                    people = set()  # Mrs. Westenra and Lucy Westenra are family, so the tie is enough.
                if not any(roles & group and _names(other, text) and (not people or _names(people, text))
                           for text, roles in self.sentences):
                    return f'"{claim.group()}"'
        return ""

    def _different_families(self, character: Character, other: str) -> bool:
        ours, theirs = self._surname(character.name), self._surname(other)
        return bool(ours and theirs and ours != theirs)

    def _surname(self, name: str) -> Optional[str]:
        """Unless it is not known, or may be from a marriage"""
        words = re.findall(r"[\w-]+", name)
        if words[0] in ("Mrs", "Lady"):
            return None
        if len(words) > 1:
            return words[-1]
        return self.surnames.get(words[0], words[0] if words[0] in self.surnames.values() else None)


def _name_words(text: str) -> set:
    return {word for word in re.findall(r"\b[A-Z][\w-]+", text) if word not in _TITLES}


def _names(words: set, text: str) -> bool:
    return any(re.search(rf"\b{re.escape(word)}\b", text) for word in words)
