"""Chunk: a retrievable piece of a SourceDocument."""

from dataclasses import dataclass

from orgsight.ingestion.source_document import DocumentMetadata

LINE_SEPARATOR = "\n"


class InvalidLineRange(ValueError):
    """Line numbers that do not name lines of a file."""


class InvalidChunk(ValueError):
    """A Chunk whose parts contradict its SourceDocument."""


def file_lines(text: str) -> list[str]:
    """The lines of a file as GitHub numbers them: only a line feed starts a new line, and the
    line feed that ends the file starts none. `str.splitlines` splits at more characters."""
    lines = text.split(LINE_SEPARATOR)
    if lines[-1] == "":
        lines.pop()
    return lines


@dataclass(frozen=True, slots=True)
class LineRange:
    """Lines of a file, numbered from 1 as GitHub numbers them, both ends included."""

    first: int
    last: int

    def __post_init__(self) -> None:
        if not 1 <= self.first <= self.last:
            raise InvalidLineRange(f"not a line range: {self.first}..{self.last}")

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
            raise InvalidChunk(f"a Chunk of {self.metadata.ref} has position {self.position}")
        if not self.text.startswith(self.metadata.chunk_opening):
            raise InvalidChunk(f"a Chunk of {self.metadata.ref} does not start with its heading")
        if (self.line_range is None) == self.metadata.is_code:
            raise InvalidChunk(
                f"a Chunk of {self.metadata.ref}: code, and only code, has a line range"
            )
