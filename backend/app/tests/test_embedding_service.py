import httpx
import pytest

from app.services import embedding_service
from app.services.cache import Cache
from app.services.embedding_service import EmbeddingModel, EmbeddingService

MODEL = EmbeddingModel("small", "question: {question}", "{title}: {text}")


@pytest.fixture
def requests(monkeypatch):
    """The inputs of each request. Embeddings are the number of letters and words."""
    sent = []

    def post(url, json, timeout):
        sent.append(json["input"])
        vectors = [[float(len(text)), float(len(text.split()))] for text in json["input"]]
        return httpx.Response(200, json={"embeddings": vectors}, request=httpx.Request("POST", url))

    monkeypatch.setattr(embedding_service.httpx, "post", post)
    return sent


def test_texts_are_embedded_once(tmp_path, requests):
    service = EmbeddingService(Cache(str(tmp_path / "cache.db")), MODEL)
    first = service.embed_texts("One", ["The _duke_\nspoke.", "Hello"])
    assert [list(vector) for vector in first] == [[20.0, 4.0], [10.0, 2.0]]
    assert service.embed_texts("One", ["The _duke_\nspoke.", "Hello"]) == first
    assert requests == [["One: The duke spoke.", "One: Hello"]]


def test_another_model_does_not_get_saved_embeddings(tmp_path, requests):
    cache = Cache(str(tmp_path / "cache.db"))
    EmbeddingService(cache, MODEL).embed_texts("One", ["Hello"])
    EmbeddingService(cache, MODEL._replace(name="other")).embed_texts("One", ["Hello"])
    assert len(requests) == 2


def test_long_chapters_are_sent_in_batches(tmp_path, requests):
    texts = ["word " * i for i in range(1, 71)]
    vectors = EmbeddingService(Cache(str(tmp_path / "cache.db")), MODEL).embed_texts("One", texts)
    assert [len(batch) for batch in requests] == [32, 32, 6]
    assert [vector[1] for vector in vectors] == [i + 1.0 for i in range(1, 71)]


def test_questions_are_written_as_the_model_expects(tmp_path, requests):
    EmbeddingService(Cache(str(tmp_path / "cache.db")), MODEL).embed_question("Who?")
    assert requests == [["question: Who?"]]


def test_an_empty_chapter_is_not_sent(tmp_path, requests):
    assert EmbeddingService(Cache(str(tmp_path / "cache.db")), MODEL).embed_texts("One", []) == []
    assert requests == []


def test_a_missing_model_is_reported(tmp_path, monkeypatch):
    def post(url, json, timeout):
        return httpx.Response(404, text='{"error":"model not found"}', request=httpx.Request("POST", url))

    monkeypatch.setattr(embedding_service.httpx, "post", post)
    with pytest.raises(RuntimeError, match="model not found"):
        EmbeddingService(Cache(str(tmp_path / "cache.db")), MODEL).embed_question("Who?")
