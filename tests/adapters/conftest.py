import time

import pytest

from orgsight.adapters.presidio_personal_data_finder import PresidioPersonalDataFinder
from tests.adapters.presidio_window import TEST_WINDOW_LENGTH


@pytest.fixture(scope="session")
def personal_data_finder() -> PresidioPersonalDataFinder:
    """Loads the spaCy model once per test session; short texts fit in one window."""
    return PresidioPersonalDataFinder(window_length=TEST_WINDOW_LENGTH)


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The seconds githubkit asked to sleep between retries; nothing really sleeps."""
    asked: list[float] = []
    monkeypatch.setattr(time, "sleep", asked.append)
    return asked
