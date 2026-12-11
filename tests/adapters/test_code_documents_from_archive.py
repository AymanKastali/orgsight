import gzip
import random

import pytest

from orgsight.adapters.github_code_connector import RepoCommit, code_documents_from_archive
from orgsight.adapters.indexed_code_files import MAX_INDEXED_FILE_BYTES
from orgsight.ingestion.connector import SourceReadFailed
from orgsight.ingestion.source_document import (
    DocumentMetadata,
    DocumentState,
    Source,
    SourceDocument,
    SourceDocumentRef,
)
from tests.adapters.github_archives import SHA, an_archive
from tests.ingestion.builders import REPO


def documents_of(archive: bytes) -> list[SourceDocument]:
    return list(code_documents_from_archive(RepoCommit(REPO, SHA), archive))


def paths_of(archive: bytes) -> list[str | None]:
    return [document.metadata.ref.path for document in documents_of(archive)]


def test_each_indexed_file_becomes_a_document_in_archive_order():
    archive = an_archive({"src/app.py": b"x = 1\n", "logo.png": b"\x89PNG", "README.md": b"# hi\n"})

    assert paths_of(archive) == ["src/app.py", "README.md"]


def test_a_document_holds_the_file_as_code_at_the_commit():
    [document] = documents_of(an_archive({"src/app.py": b"x = 1\n"}))

    assert document.body == "x = 1\n"
    assert document.metadata == DocumentMetadata(
        ref=SourceDocumentRef(REPO, path="src/app.py"),
        source=Source.CODE,
        title="src/app.py",
        permalink=f"https://github.com/pallets/markupsafe/blob/{SHA}/src/app.py",
        author_login=None,
        created_at=None,
        updated_at=None,
        version=SHA,
        state=DocumentState.CURRENT,
    )


def test_a_path_with_a_space_and_a_hash_gives_a_valid_permalink():
    [document] = documents_of(an_archive({"docs/my notes #1.md": b"# hi\n"}))

    assert document.metadata.ref.path == "docs/my notes #1.md"
    assert document.metadata.permalink.endswith(f"/blob/{SHA}/docs/my%20notes%20%231.md")


def test_a_symbolic_link_is_skipped():
    archive = an_archive({"README.md": b"# hi\n"}, links={"notes.md": "/etc/passwd"})

    assert paths_of(archive) == ["README.md"]


def test_a_file_over_the_size_limit_is_skipped_and_one_at_the_limit_is_read():
    at_the_limit = b"x" * MAX_INDEXED_FILE_BYTES
    archive = an_archive({"big.py": at_the_limit + b"x", "edge.py": at_the_limit})

    assert paths_of(archive) == ["edge.py"]


def test_binary_and_blank_files_with_a_code_name_are_skipped():
    archive = an_archive(
        {"data.py": b"\xff\xfe", "nul.py": b"a\x00b", "pkg/__init__.py": b"", "ok.py": b"x\n"}
    )

    assert paths_of(archive) == ["ok.py"]


def test_an_archive_with_no_indexed_file_gives_no_document():
    assert documents_of(an_archive({"logo.png": b"\x89PNG"})) == []


def an_archive_of_many_files() -> bytes:
    """Damage in the middle of this archive makes `tarfile` alone stop at file 30 of 60 silently."""
    letters = random.Random(7)
    return an_archive(
        {
            f"m{number}.py": "".join(letters.choice("abcdefgh =\n") for _ in range(3000)).encode()
            for number in range(60)
        }
    )


def a_damaged(archive: bytes) -> bytes:
    middle = len(archive) // 2
    return archive[:middle] + bytes([archive[middle] ^ 0xFF]) + archive[middle + 1 :]


@pytest.mark.parametrize(
    "unreadable",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b"not an archive", id="not gzip"),
        pytest.param(gzip.compress(b"not a tar"), id="gzip that holds no tar"),
        pytest.param(an_archive({"a.py": b"x = 1\n" * 5000})[:200], id="cut short"),
        pytest.param(a_damaged(an_archive_of_many_files()), id="damaged"),
    ],
)
def test_an_unreadable_archive_fails_the_read_instead_of_giving_fewer_documents(unreadable):
    with pytest.raises(SourceReadFailed) as failure:
        documents_of(unreadable)

    assert "pallets/markupsafe" in str(failure.value)
    assert failure.value.__cause__ is None
    assert failure.value.__context__ is None
