import pytest

from orgsight.adapters.code_outline_by_file_type import CodeOutlineByFileType
from orgsight.adapters.markdown_heading_outline import MarkdownHeadingOutline
from orgsight.adapters.tree_sitter_code_outline import TreeSitterCodeOutline
from orgsight.ingestion.chunk import LineRange
from orgsight.ingestion.chunking import MAX_CHUNK_CHARACTERS, chunk_document
from orgsight.ingestion.source_document import SourceDocument
from tests.adapters.outline_samples import GO, JAVASCRIPT, MARKDOWN, PYTHON, TYPESCRIPT
from tests.ingestion.builders import a_code_metadata
from tests.ingestion.fakes import FixedOutline

CODE_SECTIONS = [LineRange(1, 1)]
MARKDOWN_SECTIONS_OF_THE_FAKE = [LineRange(2, 2)]


def an_outline_of_fakes() -> CodeOutlineByFileType:
    return CodeOutlineByFileType(
        code=FixedOutline(LineRange(1, 1)), markdown=FixedOutline(LineRange(2, 2))
    )


@pytest.mark.parametrize("path", ["README.md", "docs/GUIDE.MD"])
def test_a_markdown_path_goes_to_the_markdown_outline(path):
    assert an_outline_of_fakes().section_ranges(path, "a\nb\n") == MARKDOWN_SECTIONS_OF_THE_FAKE


@pytest.mark.parametrize("path", ["src/app.py", "Dockerfile", "notes.markdown", "md"])
def test_any_other_path_goes_to_the_code_outline(path):
    assert an_outline_of_fakes().section_ranges(path, "a\nb\n") == CODE_SECTIONS


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("client.py", PYTHON),
        ("main.go", GO),
        ("app.js", JAVASCRIPT),
        ("app.jsx", JAVASCRIPT),
        ("user.ts", TYPESCRIPT),
        ("user.tsx", TYPESCRIPT),
        ("README.md", MARKDOWN),
        ("config.yaml", "a: 1\n"),
    ],
)
def test_the_real_outline_passes_the_domain_check(path, text):
    outline = CodeOutlineByFileType(TreeSitterCodeOutline(), MarkdownHeadingOutline())
    document = SourceDocument(a_code_metadata(path), text)

    chunks = chunk_document(document, outline)  # raises InvalidOutline on a bad outline

    assert chunks
    assert all(len(chunk.text) <= MAX_CHUNK_CHARACTERS for chunk in chunks)
