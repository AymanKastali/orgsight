"""Finding personal data with Presidio.

spaCy's named-entity model finds names from context; Presidio's pattern
recognizers find emails, phone numbers, cards, IBANs and IP addresses.
"""

from collections.abc import Iterator

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import SpacyNlpEngine

from orgsight.ingestion.redaction import Finding, FindingKind

LANGUAGE = "en"
SPACY_MODEL = "en_core_web_lg"
# Long enough that an email or a name cut by one window's edge is whole in the next.
WINDOW_OVERLAP = 1_000
FINDING_KIND_OF_PRESIDIO_LABEL = {
    "EMAIL_ADDRESS": FindingKind.EMAIL,
    "PHONE_NUMBER": FindingKind.PHONE,
    "CREDIT_CARD": FindingKind.CARD,
    "IBAN_CODE": FindingKind.IBAN,
    "IP_ADDRESS": FindingKind.IP_ADDRESS,
    "PERSON": FindingKind.PERSON,
}


class PresidioPersonalDataFinder:
    """Loads the spaCy model when built, which takes seconds: build one and reuse it.

    Matches scoring below `score_threshold` are dropped. Texts longer than
    `max_length` characters are analyzed in overlapping windows, never skipped.
    """

    def __init__(self, score_threshold: float = 0.3, max_length: int = 1_000_000) -> None:
        if max_length <= WINDOW_OVERLAP:
            raise ValueError(f"max_length must exceed the {WINDOW_OVERLAP}-character overlap")
        self._score_threshold = score_threshold
        self._max_length = max_length
        self._analyzer = _analyzer_on_spacy_model(max_length)

    def find_personal_data(self, text: str, kinds: frozenset[FindingKind]) -> list[Finding]:
        presidio_labels = [
            label for label, kind in FINDING_KIND_OF_PRESIDIO_LABEL.items() if kind in kinds
        ]
        # Presidio reads an empty label list as "every label".
        if not text or not presidio_labels:
            return []
        return [
            finding
            for start, end in _windows(len(text), self._max_length)
            for finding in self._find_in_window(text[start:end], start, presidio_labels)
        ]

    def _find_in_window(
        self, window_text: str, window_start: int, presidio_labels: list[str]
    ) -> list[Finding]:
        results = self._analyzer.analyze(
            text=window_text,
            language=LANGUAGE,
            entities=presidio_labels,
            score_threshold=self._score_threshold,
        )
        return [
            Finding(
                FINDING_KIND_OF_PRESIDIO_LABEL[result.entity_type],
                window_start + result.start,
                window_start + result.end,
            )
            for result in results
        ]


def _analyzer_on_spacy_model(max_length: int) -> AnalyzerEngine:
    """spaCy refuses texts over its own max_length; it is set from ours so the two never differ."""
    nlp_engine = SpacyNlpEngine(models=[{"lang_code": LANGUAGE, "model_name": SPACY_MODEL}])
    nlp_engine.load()
    nlp_engine.get_nlp(LANGUAGE).max_length = max_length
    return AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=[LANGUAGE])


def _windows(text_length: int, max_length: int) -> Iterator[tuple[int, int]]:
    """Start and end offsets of windows of at most max_length, each overlapping the previous."""
    start = 0
    while True:
        end = min(start + max_length, text_length)
        yield start, end
        if end == text_length:
            return
        start = end - WINDOW_OVERLAP
