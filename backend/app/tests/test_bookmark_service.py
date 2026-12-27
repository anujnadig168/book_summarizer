import pytest

from app.services.bookmark_service import BadPlace, describe, find_percent, find_phrase, scene_before

BOOK = {"id": 1, "title": "Book", "author": "Author", "chapters": [
    {"title": "I", "text": "It was a dark night. “Don’t go,” said Anna, and\nshe closed the old door. Then it rained."},
    {"title": "II", "text": "In the morning Anna left the quiet town for good. It was a dark night when she came back."},
]}


def read_text(place):
    return BOOK["chapters"][place["chapter"] - 1]["text"][:place["offset"]]


@pytest.mark.parametrize("phrase", [
    "said Anna, and she closed the old door",
    "SAID ANNA AND SHE   CLOSED THE OLD DOOR!",
    "\"Don't go\" said Anna and she closed the old door",
    "said Anna and she shut the old door",  # wrong word
    "said Anna and she closed the door",  # missing word
    "said Anna and then she closed the old door",  # extra word
])
def test_phrase_is_found_despite_small_differences(phrase):
    places = find_phrase(BOOK, phrase)
    assert [p["chapter"] for p in places] == [1]
    assert abs(places[0]["offset"] - BOOK["chapters"][0]["text"].index("door") - 4) <= 5


def test_repeated_phrase_gives_every_place():
    places = find_phrase(BOOK, "it was a dark night")
    assert [p["chapter"] for p in places] == [1, 2]
    assert all(read_text(p).endswith("dark night") for p in places)


def test_unknown_phrase_finds_nothing():
    assert find_phrase(BOOK, "completely different words about whales") == []


@pytest.mark.parametrize("phrase", ["", "dark night", "?!"])
def test_short_phrase_is_refused(phrase):
    with pytest.raises(BadPlace):
        find_phrase(BOOK, phrase)


def test_percent_covers_the_book_and_ends_on_whole_words():
    assert find_percent(BOOK, 0.1)["chapter"] == 1
    assert find_percent(BOOK, 100)["percent"] == 100
    assert find_percent(BOOK, 100)["finished_chapter"]
    for percent in range(1, 101):
        place = find_percent(BOOK, percent)
        rest = BOOK["chapters"][place["chapter"] - 1]["text"][place["offset"]:]
        assert rest == "" or rest[0].isspace()


def test_time_left_in_the_chapter():
    book = {**BOOK, "chapters": [{"title": "I", "text": "word " * 1000}, {"title": "II", "text": "The end."}]}
    assert describe(book, 1, 5)["minutes_left"] == 4
    assert describe(book, 1, 4990)["minutes_left"] == 1
    assert describe(book, 1)["minutes_left"] == 0


def test_invalid_places_are_refused():
    for number, offset in [(0, None), (3, None), (1, 0), (1, 10_000)]:
        with pytest.raises(BadPlace):
            describe(BOOK, number, offset)


def test_scene_reaches_back_but_never_ahead():
    scene = scene_before(BOOK, 2, len("In the morning Anna"))
    assert "Then it rained." in scene
    assert scene.endswith("In the morning Anna")
