"""In-memory fakes of the ingestion ports, shared by domain and interface tests."""

from orgsight.ingestion.chunk import LineRange
from orgsight.ingestion.redaction import Finding, FindingKind


def _occurrences(text: str, needle: str) -> list[tuple[int, int]]:
    spans = []
    start = text.find(needle)
    while start != -1:
        spans.append((start, start + len(needle)))
        start = text.find(needle, start + 1)
    return spans


class SubstringSecretFinder:
    """Finds each given secret wherever it occurs."""

    def __init__(self, *secrets: str) -> None:
        self._secrets = secrets

    def find_secrets(self, text: str) -> list[Finding]:
        return [
            Finding(FindingKind.SECRET, start, end)
            for secret in self._secrets
            for start, end in _occurrences(text, secret)
        ]


class SubstringPersonalDataFinder:
    """Finds each given value as its kind, when that kind is asked for; records what was asked."""

    def __init__(self, kind_by_value: dict[str, FindingKind] | None = None) -> None:
        self._kind_by_value = kind_by_value or {}
        self.kinds_asked_by_text: dict[str, frozenset[FindingKind]] = {}

    def find_personal_data(self, text: str, kinds: frozenset[FindingKind]) -> list[Finding]:
        self.kinds_asked_by_text[text] = kinds
        return [
            Finding(kind, start, end)
            for value, kind in self._kind_by_value.items()
            if kind in kinds
            for start, end in _occurrences(text, value)
        ]


class FixedOutline:
    """Reports the given section ranges for every file."""

    def __init__(self, *ranges: LineRange) -> None:
        self._ranges = list(ranges)

    def section_ranges(self, path: str, text: str) -> list[LineRange]:  # noqa: ARG002
        return self._ranges
