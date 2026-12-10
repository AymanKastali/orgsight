"""Chunk: a retrievable piece of a SourceDocument."""

from dataclasses import dataclass

from orgsight.ingestion.source_document import DocumentMetadata, Source

# About 1,500 to 2,000 tokens of code: small next to the embedding model's window, large enough
# for most functions. Tuned on the Golden set in phase 2.
MAX_CHUNK_CHARACTERS = 6_000


@dataclass(frozen=True, slots=True)
class LineRange:
    """Lines of a file, numbered from 1 as GitHub numbers them, both ends included."""

    first: int
    last: int

    def __post_init__(self) -> None:
        if not 1 <= self.first <= self.last:
            raise ValueError(f"not a line range: {self.first}..{self.last}")

    @property
    def anchor(self) -> str:
        """The URL fragment GitHub uses to highlight these lines of a file."""
        return f"L{self.first}-L{self.last}"

    def line_numbers(self) -> range:
        return range(self.first, self.last + 1)


@dataclass(frozen=True, slots=True)
class Chunk:
    """Its text starts with the document heading, so it reads on its own.

    `position` orders the Chunks of one SourceDocument. Code Chunks, and only they, have a
    `line_range`.
    The length limit is the chunker's rule, not checked here: a stored Chunk must still load
    after the limit is tuned.
    """

    metadata: DocumentMetadata
    position: int
    text: str
    line_range: LineRange | None
    permalink: str

    def __post_init__(self) -> None:
        if self.position < 0:
            raise ValueError(f"a Chunk of {self.metadata.ref} has position {self.position}")
        if not self.text.startswith(self.metadata.chunk_opening):
            raise ValueError(f"a Chunk of {self.metadata.ref} does not start with its heading")
        if (self.line_range is None) == (self.metadata.source is Source.CODE):
            raise ValueError(
                f"a Chunk of {self.metadata.ref}: code, and only code, has a line range"
            )
