import pytest

from app.services import background_service


@pytest.fixture(autouse=True)
def no_background_summaries(monkeypatch):
    """Keeps tests from starting work that goes on after them. Tests of that work turn it on."""
    monkeypatch.setattr(background_service, "BACKGROUND_SUMMARIES", False)
