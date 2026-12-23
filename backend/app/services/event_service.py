import re
from typing import Dict, List

from app.services.relation_service import name_words, sentences

# What an answer may claim to have happened, and the words in the text that can support it
_EVENTS = {
    "a marriage proposal": (
        r"proposed? to (?!\w+ (?:that|a)\b)|proposes to|proposed marriage|proposes marriage|marriage proposal"
        r"|(?:accept|reject|refus|declin)\w* (?:[\w.’']+ ){0,4}(?:proposal|hand)\b|ask\w* (?:for )?(?:[\w.’']+ ){1,3}hand\b",
        r"propos|(?:offer|suit)s? of marriage|\bmarry\b|\bhis hand\b|hand in marriage|\bbe my wife\b|declar\w* (?:his|her) love",
    ),
    "an engagement": (
        r"(?:is|are|was|were|be?came|becomes?|got|gets) (?:now |secretly )?engaged(?: to\b|[.,;!”]|$)|agree[sd]? to marry",
        r"engage|betroth|marry|marri|fianc|accept",
    ),
    "a marriage": (
        r"\b(?:marries|wed|weds)\b|(?:has|have|had|is|are|was|were|got|gets) (?:now |since |recently )?married|\bmarried [A-Z]",
        r"marri|marry|\bwed|\bwife\b|\bhusband\b|bride|\bMrs\b",
    ),
    "a death": (
        r"\b(?:dies|died|is dead|was dead|is killed|was killed|were killed|kills|killed|murders|murdered|death of)\b|[’']s death\b",
        r"\bdie|\bdying|dead|death|kill|murder|slain|slew|corpse|grave|buried|funeral|lifeless|drown|hang|expire|no more"
        r"|breathed? (?:his|her) last|late (?:husband|wife|father|mother|master)|passed away|perish|widow",
    ),
    "an elopement": (r"\belop(?:es|ed)\b|ran away with|runs away with", r"elop|run away|ran away|gone off|fled|flight|Gretna"),
    "a lie": (
        r"\b(?:lies about|lied|lying to|liar|betrays|betrayed|false (?:story|claims?|account)|deceit|deceitful)\b",
        r"\blie[sd]?\b|\blying\b|\bliar|betray|\bfalse|falsehood|deceit|untru|not true|invent",
    ),
}
_EVENT_RES = {
    event: (re.compile(claim, re.IGNORECASE if event != "a marriage" else 0), re.compile(support, re.IGNORECASE))
    for event, (claim, support) in _EVENTS.items()
}
# Wishes, fears and refusals say that something did not happen, or not yet.
_UNREAL_RE = re.compile(
    r"\b(?:not|never|no|nor|if|would|could|should|may|might|must|will|wants?|wanted|wish\w*|hop(?:es?|ed|ing)|plan\w*"
    r"|intend\w*|expect\w*|insist\w*|urg\w+|fear\w*|afraid|almost|nearly|to be|hint\w*|whether|before|until|unless)\b|n[’']t\b",
    re.IGNORECASE,
)
_NOT_NAMES = {"He", "She", "They", "It", "His", "Her", "Their", "The", "This", "That", "When", "After", "At", "In", "Then"}
# "The wind died"
_THING_RE = re.compile(r"\b(?:wind|storm|fire|flames?|light|sound|noise|voices?|laughter|conversation)\b", re.IGNORECASE)
_HAND_RE = re.compile(r"\b(asks?|asked|asking|requests?|requested) (?:for )?(her|his|[A-Z]\w+)(?:[’']s)? hand\b(?! in marriage)")
_DANCE_RE = re.compile(r"\bhand\b.{0,400}\bdanc|\bdanc.{0,400}\bhand\b", re.IGNORECASE | re.DOTALL)


class EventChecker:
    """Finds claims that something decisive happened, like a proposal or a death, without support in the text.

    Small models make a small thing a big one, which readers cannot know and which looks like a
    spoiler. An event is supported when the text has a word for it close to the names in the claim.
    That does not prove that it happened that way. Meant for texts that are summaries themselves.
    """

    def __init__(self, *texts: str, near: int = 2):
        """near is how many sentences before and after may have the names"""
        self.near = near
        self.texts = [sentences(" ".join(text.split())) for text in texts]

    def problem(self, sentence: str) -> str:
        """The event that a sentence claims without support, or "" """
        for clause in re.split(r"[,;:—]\s*", sentence):
            for event, (claim, support) in _EVENT_RES.items():
                if event == "a death" and _THING_RE.search(sentence):
                    continue
                if (match := claim.search(clause)) and not self._is_unreal(event, clause[:match.start()]):
                    names = (name_words(clause) or name_words(sentence)) - _NOT_NAMES
                    if not self._supported(names, support):
                        return f'{event} in "{clause.strip()}"'
        return ""

    @staticmethod
    def _is_unreal(event: str, before: str) -> bool:
        return event != "a marriage proposal" and bool(_UNREAL_RE.search(before))

    def _supported(self, names: set, support: re.Pattern) -> bool:
        for text in self.texts:
            for number, sentence in enumerate(text):
                if support.search(sentence):
                    around = " ".join(text[max(0, number - self.near):number + self.near + 1])
                    if all(re.search(rf"\b{re.escape(name)}", around) for name in names):
                        return True
        return False


def unsupported_events(answer: str, checker: EventChecker) -> Dict[str, str]:
    """The sentences of an answer that claim an event without support, with that event"""
    found: Dict[str, str] = {}
    for sentence in all_sentences(answer):
        if problem := checker.problem(sentence):
            found[sentence] = problem
    return found


def dance_proposals(answer: str, text: str) -> Dict[str, str]:
    """The sentences that make a marriage proposal of asking someone to dance.

    In old books that is asking for someone's hand. This is the only event to check against the
    text of a book, because novels often tell real ones without a plain word for them.
    """
    if not _DANCE_RE.search(text):
        return {}
    found = unsupported_events(answer, EventChecker(text, near=4))
    found = {sentence: problem for sentence, problem in found.items() if problem.startswith("a marriage proposal")}
    for sentence in all_sentences(answer):
        if _HAND_RE.search(sentence) and "hand in marriage" not in text:
            found[sentence] = f'a marriage proposal in "{sentence}"'
    return found


def all_sentences(text: str) -> List[str]:
    return [sentence for paragraph in text.split("\n") for sentence in sentences(paragraph)]
