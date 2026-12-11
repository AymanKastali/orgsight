"""Chunking: cutting a SourceDocument where its author already cut it.

Code is cut into its sections, issues and pull requests into body, review threads and
comments. Anything too long for one Chunk is cut again at line boundaries.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from typing import Protocol

from orgsight.ingestion.chunk import LINE_SEPARATOR, Chunk, LineRange, file_lines
from orgsight.ingestion.source_document import (
    Comment,
    DocumentMetadata,
    ReviewThread,
    ReviewVerdict,
    SourceDocument,
)

# About 1,500 to 2,000 tokens of code: small next to the embedding model's window, large enough
# for most functions. Tuned on the Golden set in phase 2.
MAX_CHUNK_CHARACTERS = 6_000

PARAGRAPH_SEPARATOR = "\n\n"

_VERB_BY_VERDICT: dict[ReviewVerdict | None, str] = {
    None: "commented",
    ReviewVerdict.APPROVED: "approved",
    ReviewVerdict.CHANGES_REQUESTED: "requested changes",
    ReviewVerdict.COMMENTED: "reviewed",
}


class CodeOutline(Protocol):
    """Finds the sections a file's author cut it into.

    Top-level functions and classes for code, heading sections for Markdown, nothing for any
    other file. Sections come in file order and do not overlap.
    """

    def section_ranges(self, path: str, text: str) -> list[LineRange]: ...


class NoRoomForText(ValueError):
    """A heading so long that a Chunk has no space left for text."""


class InvalidOutline(ValueError):
    """Sections that overlap, are out of file order or reach past the end of the file."""


@dataclass(frozen=True, slots=True)
class _TextPiece:
    """Text that is packed into a Chunk with its neighbours."""

    text: str


@dataclass(frozen=True, slots=True)
class _NumberedLine(_TextPiece):
    """A line of a file, or one cut of a line too long for a Chunk."""

    number: int


@dataclass(frozen=True, slots=True)
class _LinkedText(_TextPiece):
    """Prose with the permalink of the body or comment it came from."""

    permalink: str


@dataclass(frozen=True, slots=True)
class _Excerpt:
    """What one Chunk holds below its heading."""

    text: str
    line_range: LineRange | None
    permalink: str


def chunk_document(document: SourceDocument, code_outline: CodeOutline) -> list[Chunk]:
    metadata = document.metadata
    room = _room_below_the_heading(metadata)
    if metadata.is_code:
        excerpts = _code_excerpts(document, code_outline, room)
    else:
        excerpts = _conversation_excerpts(document, room)
    return [
        Chunk(
            metadata,
            position,
            metadata.chunk_opening + excerpt.text,
            excerpt.line_range,
            excerpt.permalink,
        )
        for position, excerpt in enumerate(excerpts)
    ]


def _room_below_the_heading(metadata: DocumentMetadata) -> int:
    room = MAX_CHUNK_CHARACTERS - len(metadata.chunk_opening)
    if room < 1:
        raise NoRoomForText(f"the heading of {metadata.ref} leaves no room for text in a Chunk")
    return room


def _code_excerpts(
    document: SourceDocument, code_outline: CodeOutline, room: int
) -> Iterator[_Excerpt]:
    """Each section in file order, then the leftover lines outside every section."""
    lines = _numbered_lines(document.body)
    sections = code_outline.section_ranges(document.metadata.code_path, document.body)
    _check_outline(sections, len(lines))
    file_permalink = document.metadata.permalink
    for section in sections:
        yield from _line_excerpts(lines[section.first - 1 : section.last], file_permalink, room)
    yield from _line_excerpts(_lines_outside(sections, lines), file_permalink, room)


def _numbered_lines(text: str) -> list[_NumberedLine]:
    return [_NumberedLine(line, number) for number, line in enumerate(file_lines(text), start=1)]


def _check_outline(sections: list[LineRange], line_count: int) -> None:
    last_line_taken = 0
    for section in sections:
        if section.first <= last_line_taken or section.last > line_count:
            raise InvalidOutline(
                f"lines {section.first}..{section.last} overlap an earlier section "
                f"or pass the end of a {line_count}-line file"
            )
        last_line_taken = section.last


def _lines_outside(sections: list[LineRange], lines: list[_NumberedLine]) -> list[_NumberedLine]:
    section_line_numbers = {number for section in sections for number in section.line_numbers()}
    return [line for line in lines if line.number not in section_line_numbers]


def _line_excerpts(
    lines: list[_NumberedLine], file_permalink: str, room: int
) -> Iterator[_Excerpt]:
    """Blank lines at an excerpt's edges are left out; an excerpt of only blank lines is none."""
    for group in _packed(_fitting(lines, room), LINE_SEPARATOR, room):
        lines_with_text = _without_blank_edges(group)
        if lines_with_text:
            line_range = LineRange(lines_with_text[0].number, lines_with_text[-1].number)
            yield _Excerpt(
                _joined(lines_with_text, LINE_SEPARATOR),
                line_range,
                f"{file_permalink}#{line_range.anchor}",
            )


def _without_blank_edges(lines: list[_NumberedLine]) -> list[_NumberedLine]:
    numbers_with_text = [index for index, line in enumerate(lines) if line.text.strip()]
    if not numbers_with_text:
        return []
    return lines[numbers_with_text[0] : numbers_with_text[-1] + 1]


def _conversation_excerpts(document: SourceDocument, room: int) -> Iterator[_Excerpt]:
    """The body, then each review thread, then the comments in groups."""
    body = _LinkedText(document.body, document.metadata.permalink)
    yield from _prose_excerpts([body], room)
    for thread in document.review_threads:
        yield from _prose_excerpts(_thread_texts(thread), room)
    yield from _prose_excerpts(map(_comment_text, document.comments), room)


def _thread_texts(thread: ReviewThread) -> list[_LinkedText]:
    reviewed_code = _LinkedText(
        f"Review of {thread.path}:\n{thread.diff_hunk}", thread.comments[0].permalink
    )
    return [reviewed_code, *map(_comment_text, thread.comments)]


def _comment_text(comment: Comment) -> _LinkedText:
    verb = _VERB_BY_VERDICT[comment.verdict]
    return _LinkedText(f"{comment.author_login} {verb}:\n{comment.text}", comment.permalink)


def _prose_excerpts(texts: Iterable[_LinkedText], room: int) -> Iterator[_Excerpt]:
    """Each excerpt links to the first body or comment in it."""
    fitting_texts = [cut for text in texts for cut in _cut_at_lines(text, room)]
    for group in _packed(fitting_texts, PARAGRAPH_SEPARATOR, room):
        yield _Excerpt(_joined(group, PARAGRAPH_SEPARATOR), None, group[0].permalink)


def _cut_at_lines(linked_text: _LinkedText, room: int) -> list[_LinkedText]:
    """A body or comment too long for one Chunk becomes consecutive cuts with its permalink."""
    if len(linked_text.text) <= room:
        return [linked_text]
    lines = [
        _LinkedText(line, linked_text.permalink) for line in linked_text.text.split(LINE_SEPARATOR)
    ]
    fitting_lines = _fitting(lines, room)
    return [
        _LinkedText(_joined(group, LINE_SEPARATOR), linked_text.permalink)
        for group in _packed(fitting_lines, LINE_SEPARATOR, room)
    ]


def _fitting[Piece: _TextPiece](pieces: Iterable[Piece], room: int) -> list[Piece]:
    """Each piece, cut into pieces of at most `room` characters that keep its other fields."""
    return [
        replace(piece, text=cut) for piece in pieces for cut in _character_cuts(piece.text, room)
    ]


def _character_cuts(line: str, room: int) -> list[str]:
    """A single line too long for a Chunk (a minified bundle) has no better place to cut."""
    if len(line) <= room:
        return [line]
    return [line[start : start + room] for start in range(0, len(line), room)]


def _packed[Piece: _TextPiece](
    pieces: Iterable[Piece], separator: str, room: int
) -> Iterator[list[Piece]]:
    """Consecutive pieces grouped so that each group, joined by the separator, fits the room.
    Every piece must fit on its own."""
    group: list[Piece] = []
    group_length = 0
    for piece in pieces:
        length_if_added = group_length + len(separator) + len(piece.text)
        if group and length_if_added > room:
            yield group
            group = []
        group_length = length_if_added if group else len(piece.text)
        group.append(piece)
    if group:
        yield group


def _joined(group: Iterable[_TextPiece], separator: str) -> str:
    return separator.join(piece.text for piece in group)
