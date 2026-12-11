"""SourceDocument: one item from a Source in OrgSight's common shape."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Self


class InvalidRepo(ValueError):
    """Text that does not name a repo as `owner/name`."""


class InvalidSourceDocumentRef(ValueError):
    """Text or values that do not identify exactly one SourceDocument."""


class InvalidDocumentMetadata(ValueError):
    """Metadata whose parts contradict each other or are missing."""


class NotACodeDocument(ValueError):
    """A file path was asked of a SourceDocument that is not code."""


class InvalidReviewThread(ValueError):
    """A review thread without a comment."""


@dataclass(frozen=True, slots=True)
class Repo:
    owner: str
    name: str

    def __post_init__(self) -> None:
        if not self.owner or not self.name or "/" in self.owner or "/" in self.name:
            raise InvalidRepo(f"not a repo: owner={self.owner!r}, name={self.name!r}")

    @classmethod
    def parse(cls, text: str) -> Self:
        owner, separator, name = text.partition("/")
        if not separator:
            raise InvalidRepo(f"expected owner/name, got {text!r}")
        return cls(owner, name)

    def __str__(self) -> str:
        return f"{self.owner}/{self.name}"


@dataclass(frozen=True, slots=True)
class SourceDocumentRef:
    """Names a SourceDocument: `owner/name:path` for code, `owner/name#123` otherwise."""

    repo: Repo
    path: str | None = None
    number: int | None = None

    def __post_init__(self) -> None:
        if (self.path is None) == (self.number is None):
            raise InvalidSourceDocumentRef("a ref needs exactly one of path or number")

    @classmethod
    def parse(cls, text: str) -> Self:
        repo_text, separator, path = text.partition(":")
        if separator:
            return cls(Repo.parse(repo_text), path=path)
        repo_text, separator, number = text.partition("#")
        if separator and number.isdigit():
            return cls(Repo.parse(repo_text), number=int(number))
        raise InvalidSourceDocumentRef(f"expected owner/name:path or owner/name#123, got {text!r}")

    def __str__(self) -> str:
        if self.path is not None:
            return f"{self.repo}:{self.path}"
        return f"{self.repo}#{self.number}"


class Source(StrEnum):
    CODE = "code"
    ISSUE = "issue"
    PULL_REQUEST = "pull_request"


class DocumentState(StrEnum):
    """State as of indexing. CURRENT is code at the indexed commit."""

    OPEN = "open"
    CLOSED = "closed"
    MERGED = "merged"
    CURRENT = "current"


@dataclass(frozen=True, slots=True)
class DocumentMetadata:
    ref: SourceDocumentRef
    source: Source
    title: str
    permalink: str
    author_login: str | None
    created_at: datetime | None
    updated_at: datetime | None
    version: str
    state: DocumentState

    def __post_init__(self) -> None:
        if not self.version:
            raise InvalidDocumentMetadata(f"{self.ref} has an empty version")
        if (self.source is Source.CODE) != self.is_code:
            raise InvalidDocumentMetadata(
                f"{self.ref} as {self.source}: code, and only code, names a file"
            )

    @property
    def is_code(self) -> bool:
        return self.ref.path is not None

    @property
    def heading(self) -> str:
        """The line every Chunk starts with, so a Chunk reads on its own."""
        if self.is_code:
            return str(self.ref)
        return f"{self.ref} {self.title}"

    @property
    def chunk_opening(self) -> str:
        """What every Chunk's text begins with: the heading, then a blank line."""
        return f"{self.heading}\n\n"

    @property
    def code_path(self) -> str:
        """The path of the file a code document holds."""
        if self.ref.path is None:
            raise NotACodeDocument(f"{self.ref} is not code")
        return self.ref.path


class ReviewVerdict(StrEnum):
    """COMMENTED is a review submitted without approving or requesting changes, unlike a plain
    comment, whose verdict is None."""

    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"
    COMMENTED = "commented"


@dataclass(frozen=True, slots=True)
class Comment:
    """A comment, or, with a verdict, the summary of a review."""

    author_login: str
    text: str
    permalink: str
    verdict: ReviewVerdict | None = None


@dataclass(frozen=True, slots=True)
class ReviewThread:
    """Review comments on one diff hunk of a pull request."""

    path: str
    diff_hunk: str
    comments: tuple[Comment, ...]

    def __post_init__(self) -> None:
        if not self.comments:
            raise InvalidReviewThread(f"a review thread on {self.path} has no comment")


@dataclass(frozen=True, slots=True)
class SourceDocument:
    metadata: DocumentMetadata
    body: str
    comments: tuple[Comment, ...] = ()
    review_threads: tuple[ReviewThread, ...] = ()
