import pytest

from app.services.name_service import NameChecker, without_sentences_naming

TEXT = (
    "It was known that Mr. Bingley liked Jane. So did Mrs. Bennet, and the Bennet girls all liked "
    "Bingley, who had let Netherfield. Then Charlotte spoke to Mary."
)


@pytest.mark.parametrize("answer, expected", [
    ("Later Mrs. Benns met Mr. Bingle, who smiled.", "Later Mrs. Bennet met Mr. Bingley, who smiled."),
    ("Then Miss Bingle. jokes with Jane.", "Then Miss Bingley jokes with Jane."),
    ("Bingly’s house is Netherfeild.", "Bingley’s house is Netherfield."),
    ("Meanwhile the Bingleys met Jane.", "Meanwhile the Bingleys met Jane."),
])
def test_misspelled_names_are_corrected(answer, expected):
    assert NameChecker(TEXT).check(answer) == (expected, [])


def test_unknown_names_are_reported_not_replaced():
    answer = "Suddenly Mr. Wickham and Charles met Maria. Afterwards they left for Pemberley."
    assert NameChecker(TEXT).check(answer) == (answer, ["Wickham", "Charles", "Maria", "Pemberley"])


def test_sentences_with_unknown_names_are_left_out():
    text = "Jane met Mr. Bingley. Mr. Wickham lied. She left.\n\nWickham ran."
    assert without_sentences_naming(["Wickham"], text) == "Jane met Mr. Bingley. She left."
    assert without_sentences_naming(["Wickham"], "Wickham ran.") == "Wickham ran."
    assert without_sentences_naming([], text) == text
