"""Redaction: replacing secrets and personal data before anything is chunked, embedded or stored."""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Protocol, Self

from orgsight.ingestion.source_document import Comment, ReviewThread, SourceDocument


class InvalidFinding(ValueError):
    """Offsets that do not span any text."""


class FindingKind(StrEnum):
    """What a Finding is. The value is the label inside its `[REDACTED:<label>]` placeholder."""

    SECRET = "secret"
    EMAIL = "email"
    PHONE = "phone"
    CARD = "card"
    IBAN = "iban"
    IP_ADDRESS = "ip_address"
    PERSON = "person"


PROSE_KINDS = frozenset(FindingKind) - {FindingKind.SECRET}
# Names in code are identifiers and authors' credits, not personal data worth hiding.
CODE_KINDS = PROSE_KINDS - {FindingKind.PERSON}


@dataclass(frozen=True, slots=True)
class Finding:
    """One secret or piece of personal data located in a text, by character offsets."""

    kind: FindingKind
    start: int
    end: int

    def __post_init__(self) -> None:
        if not 0 <= self.start < self.end:
            raise InvalidFinding(f"not a span: {self.start}..{self.end}")

    def contains(self, other: Finding) -> bool:
        return self.start <= other.start and other.end <= self.end


class SecretFinder(Protocol):
    def find_secrets(self, text: str) -> list[Finding]: ...


class PersonalDataFinder(Protocol):
    def find_personal_data(self, text: str, kinds: frozenset[FindingKind]) -> list[Finding]: ...


@dataclass(frozen=True, slots=True)
class RedactionCounts:
    by_kind: Mapping[FindingKind, int] = field(default_factory=dict)

    @classmethod
    def of(cls, findings: Iterable[Finding]) -> Self:
        return cls(Counter(finding.kind for finding in findings))

    def __getitem__(self, kind: FindingKind) -> int:
        return self.by_kind.get(kind, 0)

    def __add__(self, other: Self) -> Self:
        return type(self)(Counter(self.by_kind) + Counter(other.by_kind))


@dataclass(frozen=True, slots=True)
class RedactedDocument:
    document: SourceDocument
    counts: RedactionCounts


def redact_document(
    document: SourceDocument,
    secret_finder: SecretFinder,
    personal_data_finder: PersonalDataFinder,
) -> RedactedDocument:
    """Redacts the title, body, comments and review threads.

    Author logins are GitHub metadata the Asker can already see, so they stay.
    """
    redactor = _TextRedactor(secret_finder, personal_data_finder)
    text_kinds = CODE_KINDS if document.metadata.is_code else PROSE_KINDS
    redacted = replace(
        document,
        metadata=replace(
            document.metadata, title=redactor.redact_and_count(document.metadata.title, text_kinds)
        ),
        body=redactor.redact_and_count(document.body, text_kinds),
        comments=tuple(redactor.redact_comment_and_count(comment) for comment in document.comments),
        review_threads=tuple(
            redactor.redact_review_thread_and_count(thread) for thread in document.review_threads
        ),
    )
    return RedactedDocument(redacted, redactor.counts)


def replace_findings(text: str, findings: Iterable[Finding]) -> str:
    return _replace_merged(text, merge_findings(findings))


def _replace_merged(text: str, merged_findings: Iterable[Finding]) -> str:
    pieces = []
    copied_up_to = 0
    for finding in merged_findings:
        pieces += [text[copied_up_to : finding.start], f"[REDACTED:{finding.kind}]"]
        copied_up_to = finding.end
    pieces.append(text[copied_up_to:])
    return "".join(pieces)


def merge_findings(findings: Iterable[Finding]) -> list[Finding]:
    """Merges overlapping findings into one span that keeps the earliest finding's kind.

    A secret wins over personal data found at the same offset.
    """
    merged: list[Finding] = []
    for finding in sorted(findings, key=_start_then_secrets_first):
        if merged and finding.start < merged[-1].end:
            current = merged[-1]
            merged[-1] = replace(current, end=max(current.end, finding.end))
        else:
            merged.append(finding)
    return merged


def _start_then_secrets_first(finding: Finding) -> tuple[int, bool]:
    return finding.start, finding.kind is not FindingKind.SECRET


class _TextRedactor:
    """Redacts the texts of one SourceDocument and keeps count of what it replaced.

    Every `redact_and_count` method adds what it replaced to `counts`.
    """

    def __init__(
        self, secret_finder: SecretFinder, personal_data_finder: PersonalDataFinder
    ) -> None:
        self._secret_finder = secret_finder
        self._personal_data_finder = personal_data_finder
        self._counts = RedactionCounts()

    @property
    def counts(self) -> RedactionCounts:
        return self._counts

    def redact_and_count(self, text: str, kinds: frozenset[FindingKind]) -> str:
        findings = merge_findings(
            [
                *self._secret_finder.find_secrets(text),
                *self._personal_data_finder.find_personal_data(text, kinds),
            ]
        )
        self._counts += RedactionCounts.of(findings)
        return _replace_merged(text, findings)

    def redact_comment_and_count(self, comment: Comment) -> Comment:
        return replace(comment, text=self.redact_and_count(comment.text, PROSE_KINDS))

    def redact_review_thread_and_count(self, thread: ReviewThread) -> ReviewThread:
        return replace(
            thread,
            diff_hunk=self.redact_and_count(thread.diff_hunk, CODE_KINDS),
            comments=tuple(self.redact_comment_and_count(comment) for comment in thread.comments),
        )
