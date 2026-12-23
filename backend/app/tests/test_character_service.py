from app.services.character_service import find_characters


def found(*texts):
    chapters = [{"title": f"Chapter {n}", "text": text} for n, text in enumerate(texts, 1)]
    return {c.name: [m.chapter for m in c.mentions] for c in find_characters(chapters)}


def test_forms_of_a_name_are_one_person():
    characters = found(
        "Then Elizabeth Bennet spoke to Mr. Darcy. He heard Elizabeth Bennet.",
        "Yes, said Lizzy to Darcy. And Miss Elizabeth left.",
    )
    assert characters == {"Elizabeth Bennet": [1, 1, 2, 2], "Mr. Darcy": [1, 2]}


def test_people_with_the_same_surname_stay_apart():
    characters = found(
        "Then Mr. Bennet saw Mrs. Bennet. She saw Jane Bennet and Elizabeth Bennet. "
        "Then Jane Bennet said she saw Elizabeth Bennet, and she saw her."
    )
    assert characters == {"Mr. Bennet": [1], "Mrs. Bennet": [1], "Jane Bennet": [1, 1], "Elizabeth Bennet": [1, 1]}


def test_unclear_reference_is_left_out():
    sisters = "So Jane Bennet met Elizabeth Bennet, and she smiled. So Jane Bennet and Elizabeth Bennet left. "
    assert found(sisters, "There was Miss Bennet.") == found(sisters)


def test_surname_with_title_is_the_man_with_that_full_name():
    characters = found("So Jarvis Lorry rose, and he took his hat. So Jarvis Lorry left. Then Mr. Lorry slept.")
    assert characters == {"Jarvis Lorry": [1, 1, 1]}


def test_title_alone_is_the_only_person_with_it():
    assert found("I met Count Dracula.", "There the Count smiled.") == {"Count Dracula": [1, 2]}
    assert found("I met Count Dracula and Count Orlok.", "There the Count smiled.") == {
        "Count Dracula": [1], "Count Orlok": [1],
    }


def test_place_named_after_a_person_is_not_that_person():
    characters = found("I left Castle Dracula. To Castle Dracula came Count Dracula, and there the Count sat.")
    assert characters == {"Count Dracula": [1, 1]}


def test_words_that_start_sentences_are_not_names():
    assert found("Nothing happened. Suddenly it rained. Then nothing. Rain fell on Anna.") == {"Anna": [1]}


def test_mentions_are_in_reading_order():
    text = "I met Count Dracula. There the Count smiled. Then Count Dracula left."
    [dracula] = find_characters([{"title": "Chapter 1", "text": text}])
    assert [m.start for m in dracula.mentions] == sorted(m.start for m in dracula.mentions)
    assert len(dracula.mentions) == 3
