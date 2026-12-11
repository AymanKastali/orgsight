"""Reading a repo's code from GitHub as SourceDocuments, one per indexed file."""

import gzip
import io
import tarfile
import zlib
from collections.abc import Iterator
from urllib.parse import quote

from orgsight.adapters.indexed_code_files import (
    is_indexed_content,
    is_indexed_path,
    is_indexed_size,
)
from orgsight.ingestion.connector import SourceReadFailed
from orgsight.ingestion.source_document import (
    DocumentMetadata,
    DocumentState,
    Repo,
    Source,
    SourceDocument,
    SourceDocumentRef,
)

UNREADABLE_ARCHIVE_ERRORS = (OSError, EOFError, zlib.error, tarfile.TarError)
UNCOMPRESSED_TAR_MODE = "r:"
FOLDER_SEPARATOR = "/"


def code_documents_from_archive(repo: Repo, sha: str, archive: bytes) -> Iterator[SourceDocument]:
    """Each indexed regular file of a gzip-compressed tar of the repo at `sha`, in archive order.
    Nothing is extracted to disk; links and folders are skipped."""
    for path, text in _indexed_texts_of(repo, archive).items():
        yield _code_document(repo, sha, path, text)


def code_subject(repo: Repo) -> str:
    """What is being read, as a SourceReadFailed message names it."""
    return f"code of {repo}"


def _indexed_texts_of(repo: Repo, archive: bytes) -> dict[str, str]:
    """`tarfile` alone stops at a damaged header without an error, which would read as files
    deleted from the repo; decompressing the whole archive first checks its checksum."""
    try:
        return _indexed_texts(gzip.decompress(archive))
    except UNREADABLE_ARCHIVE_ERRORS:
        pass
    # Raised outside the except block so it chains to nothing.
    raise SourceReadFailed(f"{code_subject(repo)}: the archive could not be read")


def _indexed_texts(tar_bytes: bytes) -> dict[str, str]:
    """The text of each indexed file by its path in the repo; the size is checked before any
    byte of a file is read."""
    texts = {}
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode=UNCOMPRESSED_TAR_MODE) as tar:
        for member in tar.getmembers():
            path = _path_in_repo(member)
            if member.isreg() and is_indexed_path(path) and is_indexed_size(member.size):
                content = _content_of(tar, member)
                if is_indexed_content(content):
                    texts[path] = content.decode()
    return texts


def _path_in_repo(member: tarfile.TarInfo) -> str:
    """GitHub puts every file under one top folder, `owner-name-<short sha>/`."""
    _, _, path = member.name.partition(FOLDER_SEPARATOR)
    return path


def _content_of(tar: tarfile.TarFile, regular_file: tarfile.TarInfo) -> bytes:
    file = tar.extractfile(regular_file)
    if file is None:
        return b""
    return file.read()


def _code_document(repo: Repo, sha: str, path: str, text: str) -> SourceDocument:
    metadata = DocumentMetadata(
        ref=SourceDocumentRef(repo, path=path),
        source=Source.CODE,
        title=path,
        permalink=f"https://github.com/{repo}/blob/{sha}/{quote(path)}",
        author_login=None,
        created_at=None,
        updated_at=None,
        version=sha,
        state=DocumentState.CURRENT,
    )
    return SourceDocument(metadata, text)
