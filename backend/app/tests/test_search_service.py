from app.services.search_service import PASSAGE_BYTES, SearchService, closest, split_passages

TEXT = "\n\n".join(f"Paragraph {i} is about the garden. " + "It rained. " * 30 for i in range(8))
BOOK = {"chapters": [
    {"title": "One", "text": TEXT},
    {"title": "Two", "text": "The butler came in.\n\nThen the duke was found dead."},
    {"title": "Three", "text": "It was the butler."},
]}


class FakeEmbeddings:
    """Counts two words, and remembers what it was given"""

    def __init__(self):
        self.texts = []

    def embed_question(self, question):
        return [float(question.count("butler")), float(question.count("garden"))]

    def embed_texts(self, title, texts):
        self.texts += texts
        return [self.embed_question(text) for text in texts]


def test_the_best_passage_comes_first():
    found = SearchService(FakeEmbeddings()).search(BOOK, 3, 1000, "What about the garden?")
    assert found[0].chapter == 1
    found = SearchService(FakeEmbeddings()).search(BOOK, 3, 1000, "Who is the butler?")
    assert {passage.chapter for passage in found[:2]} == {2, 3}


def test_nothing_after_the_bookmark_is_searched():
    embeddings = FakeEmbeddings()
    found = SearchService(embeddings).search(BOOK, 2, BOOK["chapters"][1]["text"].index("Then"), "Who is the butler?")
    assert found[0].text.strip() == "The butler came in."
    assert {passage.chapter for passage in found} == {1, 2}
    assert not any("dead" in text or "It was the butler" in text for text in embeddings.texts)


def test_a_bookmark_at_the_start_of_a_chapter():
    found = SearchService(FakeEmbeddings()).search(BOOK, 2, 0, "Who is the butler?")
    assert {passage.chapter for passage in found} == {1}


def test_passages_are_short_and_know_their_place():
    passages = split_passages(4, TEXT)
    assert len(passages) > 1
    assert "".join(passage.text for passage in passages) == TEXT
    for passage in passages:
        assert passage.chapter == 4
        assert len(passage.text.encode()) <= PASSAGE_BYTES
        assert TEXT[passage.start:].startswith(passage.text)


def test_closest_embedding_comes_first():
    assert closest([[1, 0], [0, 1], [0.6, 0.8]], [0, 1]) == [1, 2, 0]
