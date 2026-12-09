import pytest

from orgsight.adapters.presidio_personal_data_finder import PresidioPersonalDataFinder


@pytest.fixture(scope="session")
def personal_data_finder() -> PresidioPersonalDataFinder:
    """Loads the spaCy model once per test session.

    A small max_length keeps the long-text tests small; short texts fit in one window.
    """
    return PresidioPersonalDataFinder(max_length=3_000)
