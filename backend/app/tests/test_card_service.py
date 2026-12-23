from unittest.mock import MagicMock

import pytest

from app.services.card_service import CardMaker, _fit
from app.services.character_service import find_characters
from app.services.relation_service import RelationChecker

BOOK = {"title": "Book"}
TEXT = "It was then that Mr. Hill, a doctor, came to the village. Later Mr. Hill met Anna Lee. So Mr. Hill left."


def make(texts, answers, notes=(), people=None):
    """The cards, and the prompts for them, from a model that gives these answers in turn"""
    answers, prompts = list(answers), []

    def generate(prompt, tokens, schema=None):
        if schema:
            names = schema["properties"]["people"]["items"]["enum"]
            return {"people": names if people is None else people}
        prompts.append(prompt)
        return answers.pop(0) if len(answers) > 1 else answers[0]

    llm = MagicMock(num_ctx=4096)
    llm.generate.side_effect = generate
    chapters = [{"title": f"Chapter {n}", "text": text} for n, text in enumerate(texts, 1)]
    return list(CardMaker(llm).cards(BOOK, chapters, list(notes))), prompts


def test_card_is_written_from_the_book_and_the_summaries():
    [card], [prompt] = make([TEXT, "Nothing."], ["Mr. Hill was a doctor.\n\nHe came and left."],
                            ["Mr. Hill treated the sick. Others slept.", "Then Hill fell ill."])
    assert card == {"name": "Mr. Hill", "chapters": [1], "about": "Mr. Hill was a doctor. He came and left."}
    assert "Mr. Hill, a doctor, came" in prompt
    assert "Chapter 1: Mr. Hill treated the sick." in prompt and "Chapter 2: Then Hill fell ill." in prompt
    assert "Others slept" not in prompt


def test_places_get_no_card():
    texts = ["We walked to Dover with Anna. We left Dover and Anna. We missed Dover and also Anna."]
    cards, _ = make(texts, ["Anna walked."], people=["Anna"])
    assert [card["name"] for card in cards] == ["Anna"]


def test_unsupported_tie_is_asked_again():
    [card], prompts = make([TEXT], ["Mr. Hill was the brother of Anna Lee.", "Mr. Hill was a doctor."])
    assert card["about"] == "Mr. Hill was a doctor."
    assert "Mr. Hill is not the brother of Anna Lee" in prompts[1]


def test_sentence_that_stays_wrong_is_left_out():
    [card], prompts = make([TEXT], ["Mr. Hill was the brother of Anna Lee. He left. He met Voldemort."])
    assert card["about"] == "Mr. Hill left." and len(prompts) == 2


def test_birth_order_is_left_out():
    [card], _ = make([TEXT], ["Mr. Hill was a younger brother and a doctor. He was the eldest of the sons."])
    assert card["about"] == "Mr. Hill was a brother and a doctor. He was one of the sons."


def test_long_lists_are_thinned_evenly_and_keep_the_end():
    lines = [f"line {n:03}" for n in range(200)]
    kept = _fit(lines, 600)
    assert sum(len(line) + 1 for line in kept) <= 600
    assert kept[-8:] == lines[-8:] and kept[0] < "line 010"
    assert any("line 080" < line < "line 120" for line in kept)


@pytest.mark.parametrize("sentence, wrong", [
    ("Miss Bingley was the sister of Mr. Darcy.", True),
    ("Miss Bingley was a guest with her brother, Mr. Darcy.", True),
    ("Miss Bingley was the sister of Mr. Bingley.", False),
    ("Miss Bingley was the brother of a married man.", True),
    ("Miss Bingley was a cousin of Mr. Darcy.", True),
    ("Miss Bingley disliked Mr. Darcy's aunt, Lady Catherine.", False),
    ("Miss Bingley danced with Mr. Darcy.", False),
])
def test_ties(sentence, wrong):
    text = (
        "There Miss Bingley was with Mr. Bingley, her brother. There was Mr. Darcy with Miss Bingley. "
        "There Lady Catherine, the aunt of Mr. Darcy, slept."
    )
    characters = find_characters([{"text": text}])
    person = next(c for c in characters if c.name == "Miss Bingley")
    assert bool(RelationChecker([text], characters).problem(sentence, person)) == wrong


def test_family_with_the_same_surname():
    text = "There Mrs. Lee saw Lucy Lee. Her mother told Lucy to sleep. So Lucy Lee slept."
    characters = find_characters([{"text": text}])
    person = next(c for c in characters if c.name == "Mrs. Lee")
    checker = RelationChecker([text], characters)
    assert not checker.problem("Mrs. Lee was the mother of Lucy Lee.", person)
    assert not checker.problem("Mrs. Lee was Lucy's mother.", person)
