"""Finding personal data with Presidio.

spaCy's named-entity model finds names from context; Presidio's pattern
recognizers find emails, phone numbers, cards, IBANs and IP addresses.
"""

import logging
from collections.abc import Generator, Iterator
from contextlib import contextmanager

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import SpacyNlpEngine

from orgsight.ingestion.redaction import Finding, FindingKind

LANGUAGE = "en"
SPACY_MODEL = "en_core_web_lg"
# Presidio's pattern recognizers score weak matches (phone numbers especially) below its default
# of 0.5. Personal data must not leak, so the threshold is lowered to keep those matches.
SCORE_THRESHOLD = 0.3
# Long enough that an email or a name cut by one window's edge is whole in the next.
WINDOW_OVERLAP = 1_000
# spaCy's own `max_length` is 1,000,000 characters; a window is never longer.
DEFAULT_WINDOW_LENGTH = 1_000_000
FINDING_KIND_OF_PRESIDIO_LABEL = {
    "EMAIL_ADDRESS": FindingKind.EMAIL,
    "PHONE_NUMBER": FindingKind.PHONE,
    "CREDIT_CARD": FindingKind.CARD,
    "IBAN_CODE": FindingKind.IBAN,
    "IP_ADDRESS": FindingKind.IP_ADDRESS,
    "PERSON": FindingKind.PERSON,
}


class InvalidWindowLength(ValueError):
    """A window too short to overlap its neighbour."""


class PresidioPersonalDataFinder:
    """Loads the spaCy model when built, which takes seconds: build one and reuse it.

    Matches scoring below `SCORE_THRESHOLD` are dropped. Texts longer than
    `window_length` characters are analyzed in overlapping windows, never skipped.
    """

    def __init__(self, window_length: int = DEFAULT_WINDOW_LENGTH) -> None:
        if window_length <= WINDOW_OVERLAP:
            raise InvalidWindowLength(
                f"window_length must exceed the {WINDOW_OVERLAP}-character overlap"
            )
        self._window_length = window_length
        self._analyzer = _analyzer_on_spacy_model(window_length)

    def find_personal_data(self, text: str, kinds: frozenset[FindingKind]) -> list[Finding]:
        presidio_labels = [
            label for label, kind in FINDING_KIND_OF_PRESIDIO_LABEL.items() if kind in kinds
        ]
        # Presidio reads an empty label list as "every label".
        if not text or not presidio_labels:
            return []
        return [
            finding
            for start, end in _windows(len(text), self._window_length)
            for finding in self._find_in_window(text[start:end], start, presidio_labels)
        ]

    def _find_in_window(
        self, window_text: str, window_start: int, presidio_labels: list[str]
    ) -> list[Finding]:
        results = self._analyzer.analyze(
            text=window_text,
            language=LANGUAGE,
            entities=presidio_labels,
            score_threshold=SCORE_THRESHOLD,
        )
        return [
            Finding(
                FINDING_KIND_OF_PRESIDIO_LABEL[result.entity_type],
                window_start + result.start,
                window_start + result.end,
            )
            for result in results
        ]


def _analyzer_on_spacy_model(window_length: int) -> AnalyzerEngine:
    """spaCy refuses texts over its own max_length; it is set to the window length, so a window
    always fits."""
    nlp_engine = SpacyNlpEngine(models=[{"lang_code": LANGUAGE, "model_name": SPACY_MODEL}])
    nlp_engine.load()
    nlp_engine.get_nlp(LANGUAGE).max_length = window_length
    with _presidio_warnings_silenced():
        return AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=[LANGUAGE])


@contextmanager
def _presidio_warnings_silenced() -> Generator[None]:
    """Presidio's default configuration lists recognizers for other languages, and building an
    English-only analyzer warns once for each one it skips. Those warnings say nothing about our
    texts, so they are muted while the analyzer is built, and only then."""
    presidio_logger = logging.getLogger("presidio-analyzer")
    level_before = presidio_logger.level
    presidio_logger.setLevel(logging.ERROR)
    try:
        yield
    finally:
        presidio_logger.setLevel(level_before)


def _windows(text_length: int, window_length: int) -> Iterator[tuple[int, int]]:
    """Start and end offsets of windows of at most window_length, each overlapping the previous."""
    start = 0
    while True:
        end = min(start + window_length, text_length)
        yield start, end
        if end == text_length:
            return
        start = end - WINDOW_OVERLAP
