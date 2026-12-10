"""Outlining Markdown files by their `#` and `##` headings, with markdown-it."""

from collections.abc import Iterator
from typing import override

from markdown_it import MarkdownIt
from markdown_it.token import Token

from orgsight.ingestion.chunk import LineRange, file_lines
from orgsight.ingestion.chunking import CodeOutline

HEADING_OPEN_TOKEN = "heading_open"
CUTTING_HEADING_TAGS = frozenset({"h1", "h2"})
# Only `#`-style headings cut: markdown-it reads YAML front matter (`title: x` over `---`) as an
# underlined heading.
HASH_HEADING_MARKUP = "#"
TOP_LEVEL = 0
BYTE_ORDER_MARK = "\ufeff"
FRONT_MATTER_FENCE = "---"


class MarkdownHeadingOutline(CodeOutline):
    """A section runs from a top-level `#` or `##` heading to the line before the next one, or
    to the end of the file. Lines before the first such heading, and YAML front matter, are in
    no section."""

    def __init__(self) -> None:
        self._parser = MarkdownIt("commonmark")

    @override
    def section_ranges(self, path: str, text: str) -> list[LineRange]:
        # markdown-it keeps a leading byte order mark, which hides a heading on the first line;
        # GitHub drops it. It is not a line feed, so no line number moves.
        text = text.removeprefix(BYTE_ORDER_MARK)
        return _ranges_starting_at(self._section_first_lines(text), len(file_lines(text)))

    def _section_first_lines(self, text: str) -> list[int]:
        front_matter_line_count = _front_matter_line_count(text)
        return [
            line for line in self._cutting_heading_lines(text) if line > front_matter_line_count
        ]

    def _cutting_heading_lines(self, text: str) -> Iterator[int]:
        for token in self._parser.parse(_as_the_domain_counts_lines(text)):
            if _is_cutting_heading(token) and token.map is not None:
                yield _first_line(token.map)


def _ranges_starting_at(first_lines: list[int], last_line_of_file: int) -> list[LineRange]:
    """Each range ends on the line before the next one starts; the last ends with the file."""
    last_lines = [first_line - 1 for first_line in first_lines[1:]]
    if first_lines:
        last_lines.append(last_line_of_file)
    return [LineRange(first, last) for first, last in zip(first_lines, last_lines, strict=True)]


def _as_the_domain_counts_lines(text: str) -> str:
    """markdown-it starts a new line at a lone carriage return and the domain does not; a space
    in its place keeps both line counts equal and changes no heading."""
    return text.replace("\r", " ")


def _front_matter_line_count(text: str) -> int:
    """YAML front matter runs from a `---` first line to the next `---` line; a `#` comment in it
    is not a heading."""
    lines = [line.rstrip() for line in file_lines(text)]
    if not lines or lines[0] != FRONT_MATTER_FENCE:
        return 0
    closing_fences = (
        number for number, line in enumerate(lines[1:], start=2) if line == FRONT_MATTER_FENCE
    )
    return next(closing_fences, 0)


def _is_cutting_heading(token: Token) -> bool:
    """Headings inside a quote or a list item, or deeper than `##`, stay inside their section."""
    return (
        token.type == HEADING_OPEN_TOKEN
        and token.level == TOP_LEVEL
        and token.tag in CUTTING_HEADING_TAGS
        and token.markup.startswith(HASH_HEADING_MARKUP)
    )


def _first_line(block_line_map: list[int]) -> int:
    """markdown-it numbers lines from 0; a block's line map is its first line and the line
    after its last."""
    first_line_from_zero, _ = block_line_map
    return first_line_from_zero + 1
