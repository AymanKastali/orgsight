"""Reading a repo's code from GitHub as SourceDocuments, one per indexed file."""

import gzip
import io
import tarfile
import zlib
from collections.abc import Iterator
from typing import override
from urllib.parse import quote

from githubkit import GitHub

from orgsight.adapters.github_read_failure import GitHubRefusal, ask_github
from orgsight.adapters.indexed_code_files import (
    is_indexed_content,
    is_indexed_path,
    is_indexed_size,
)
from orgsight.ingestion.connector import Connector, SourceReadFailed
from orgsight.ingestion.source_document import (
    DocumentMetadata,
    DocumentState,
    Repo,
    Source,
    SourceDocument,
    SourceDocumentRef,
)

EMPTY_REPO_STATUS = 409
ONLY_THE_NEWEST = 1
UNREADABLE_ARCHIVE_ERRORS = (OSError, EOFError, zlib.error, tarfile.TarError)
UNCOMPRESSED_TAR_MODE = "r:"
FOLDER_SEPARATOR = "/"


class GitHubCodeConnector(Connector):
    """Reads the files of a repo's default branch at its newest commit."""

    source = Source.CODE

    def __init__(self, client: GitHub) -> None:
        self._client = client

    @override
    def read(self, repo: Repo) -> Iterator[SourceDocument]:
        for sha in self._newest_commit_shas(repo):
            # The archive is asked for by SHA, not branch, so a push in between cannot make the
            # text and the version disagree.
            yield from code_documents_from_archive(repo, sha, self._archive(repo, sha))

    def _newest_commit_shas(self, repo: Repo) -> list[str]:
        """At most one: the SHA of the default branch's newest commit; none for an empty repo."""
        commits = ask_github(
            code_subject(repo),
            lambda: (
                self._client.rest.repos.list_commits(
                    repo.owner, repo.name, per_page=ONLY_THE_NEWEST
                ).parsed_data
            ),
            expected_refusals=frozenset({EMPTY_REPO_STATUS}),
        )
        if isinstance(commits, GitHubRefusal):
            return []
        return [commit.sha for commit in commits]

    def _archive(self, repo: Repo, sha: str) -> bytes:
        archive = ask_github(
            code_subject(repo),
            lambda: (
                self._client.rest.repos.download_tarball_archive(repo.owner, repo.name, sha).content
            ),
        )
        if isinstance(archive, GitHubRefusal):
            raise SourceReadFailed(f"{code_subject(repo)}: GitHub answered {archive.status}")
        return archive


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
