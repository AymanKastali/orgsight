"""Redaction: replacing secrets and personal data before anything is chunked, embedded or stored."""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Protocol, Self

from orgsight.ingestion.source_document import Comment, ReviewThread, Source, SourceDocument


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
            raise ValueError(f"not a span: {self.start}..{self.end}")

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
    is_code = document.metadata.source is Source.CODE
    text_kinds = CODE_KINDS if is_code else PROSE_KINDS
    redacted = replace(
        document,
        metadata=replace(
            document.metadata, title=redactor.redact(document.metadata.title, text_kinds)
        ),
        body=redactor.redact(document.body, text_kinds),
        comments=tuple(redactor.redact_comment(comment) for comment in document.comments),
        review_threads=tuple(
            redactor.redact_review_thread(thread) for thread in document.review_threads
        ),
    )
    return RedactedDocument(redacted, redactor.counts)


def replace_findings(text: str, findings: Iterable[Finding]) -> str:
    pieces = []
    copied_up_to = 0
    for finding in merge_findings(findings):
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
    """Redacts the texts of one SourceDocument and keeps count of what it replaced."""

    def __init__(
        self, secret_finder: SecretFinder, personal_data_finder: PersonalDataFinder
    ) -> None:
        self._secret_finder = secret_finder
        self._personal_data_finder = personal_data_finder
        self.counts = RedactionCounts()

    def redact(self, text: str, kinds: frozenset[FindingKind]) -> str:
        findings = merge_findings(
            [
                *self._secret_finder.find_secrets(text),
                *self._personal_data_finder.find_personal_data(text, kinds),
            ]
        )
        self.counts += RedactionCounts.of(findings)
        return replace_findings(text, findings)

    def redact_comment(self, comment: Comment) -> Comment:
        return replace(comment, text=self.redact(comment.text, PROSE_KINDS))

    def redact_review_thread(self, thread: ReviewThread) -> ReviewThread:
        return replace(
            thread,
            diff_hunk=self.redact(thread.diff_hunk, CODE_KINDS),
            comments=tuple(self.redact_comment(comment) for comment in thread.comments),
        )
