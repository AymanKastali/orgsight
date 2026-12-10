"""Choosing the outline that knows a file's type."""

from typing import override

from orgsight.adapters.file_extension import file_extension
from orgsight.ingestion.chunk import LineRange
from orgsight.ingestion.chunking import CodeOutline

MARKDOWN_EXTENSION = ".md"


class CodeOutlineByFileType(CodeOutline):
    """Outlines a `.md` file with `markdown` and every other file with `code`."""

    def __init__(self, code: CodeOutline, markdown: CodeOutline) -> None:
        self._code = code
        self._markdown = markdown

    @override
    def section_ranges(self, path: str, text: str) -> list[LineRange]:
        return self._outline_for(path).section_ranges(path, text)

    def _outline_for(self, path: str) -> CodeOutline:
        if file_extension(path) == MARKDOWN_EXTENSION:
            return self._markdown
        return self._code
