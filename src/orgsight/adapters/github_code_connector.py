"""Reading a repo's code from GitHub as SourceDocuments, one per indexed file."""

import gzip
import io
import tarfile
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from typing import override
from urllib.parse import quote

from githubkit import GitHub, Response
from githubkit_schemas.latest.models import Commit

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

# GitHub's answer to listing the commits of a repo that has none.
EMPTY_REPO_STATUS = 409
ONLY_THE_NEWEST = 1
UNREADABLE_ARCHIVE_ERRORS = (OSError, EOFError, zlib.error, tarfile.TarError)
UNCOMPRESSED_TAR_MODE = "r:"
FOLDER_SEPARATOR = "/"


@dataclass(frozen=True, slots=True)
class RepoCommit:
    """A repo at one commit: the version every file read from its archive belongs to."""

    repo: Repo
    sha: str

    def permalink(self, path: str) -> str:
        return f"https://github.com/{self.repo}/blob/{self.sha}/{quote(path)}"


class GitHubCodeConnector(Connector):
    """Reads the files of a repo's default branch at its newest commit."""

    source = Source.CODE

    def __init__(self, client: GitHub) -> None:
        self._client = client

    @override
    def read(self, repo: Repo) -> Iterator[SourceDocument]:
        for commit in self._newest_commits(repo):
            # The archive is asked for by SHA, not branch, so a push in between cannot make the
            # text and the version disagree.
            yield from code_documents_from_archive(commit, self._archive(commit))

    def _newest_commits(self, repo: Repo) -> list[RepoCommit]:
        """At most one: the default branch's newest commit; none for an empty repo."""
        commits = ask_github(
            code_subject(repo),
            lambda: list_newest_commit(self._client, repo).parsed_data,
            expected_refusals=frozenset({EMPTY_REPO_STATUS}),
        )
        if isinstance(commits, GitHubRefusal):
            return []
        return [RepoCommit(repo, commit.sha) for commit in commits]

    def _archive(self, commit: RepoCommit) -> bytes:
        repo = commit.repo
        return ask_github(
            code_subject(repo),
            lambda: (
                self._client.rest.repos.download_tarball_archive(
                    repo.owner, repo.name, commit.sha
                ).content
            ),
        )


def list_newest_commit(client: GitHub, repo: Repo) -> Response[list[Commit]]:
    """GitHub's list of the default branch's commits, cut to the newest one."""
    return client.rest.repos.list_commits(repo.owner, repo.name, per_page=ONLY_THE_NEWEST)


def code_documents_from_archive(commit: RepoCommit, archive: bytes) -> Iterator[SourceDocument]:
    """Each indexed regular file of a gzip-compressed tar of the repo at `commit`, in archive
    order. Nothing is extracted to disk; links and folders are skipped."""
    for path, text in _indexed_texts_of_archive(commit.repo, archive).items():
        yield _code_document(commit, path, text)


def code_subject(repo: Repo) -> str:
    """What is being read, as a SourceReadFailed message names it."""
    return f"code of {repo}"


def _indexed_texts_of_archive(repo: Repo, archive: bytes) -> dict[str, str]:
    """`tarfile` alone stops at a damaged header without an error, which would read as files
    deleted from the repo; decompressing the whole archive first checks its checksum."""
    try:
        return _indexed_texts_of_tar(gzip.decompress(archive))
    except UNREADABLE_ARCHIVE_ERRORS:
        pass
    # Raised outside the except block so it chains to nothing.
    raise SourceReadFailed(f"{code_subject(repo)}: the archive could not be read")


def _indexed_texts_of_tar(tar_bytes: bytes) -> dict[str, str]:
    """The text of each indexed file by its path in the repo."""
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode=UNCOMPRESSED_TAR_MODE) as tar:
        return {
            path: content.decode()
            for path, content in _indexed_files(tar)
            if is_indexed_content(content)
        }


def _indexed_files(tar: tarfile.TarFile) -> Iterator[tuple[str, bytes]]:
    """The path and content of each file whose type, path and size are indexed; the size is
    checked before any byte of a file is read."""
    for member in tar.getmembers():
        if _is_indexed_member(member):
            yield _path_in_repo(member), _content_of(tar, member)


def _is_indexed_member(member: tarfile.TarInfo) -> bool:
    return (
        member.isreg() and is_indexed_path(_path_in_repo(member)) and is_indexed_size(member.size)
    )


def _path_in_repo(member: tarfile.TarInfo) -> str:
    """GitHub puts every file under one top folder, `owner-name-<short sha>/`."""
    _, _, path = member.name.partition(FOLDER_SEPARATOR)
    return path


def _content_of(tar: tarfile.TarFile, regular_file: tarfile.TarInfo) -> bytes:
    file = tar.extractfile(regular_file)
    if file is None:
        return b""
    return file.read()


def _code_document(commit: RepoCommit, path: str, text: str) -> SourceDocument:
    metadata = DocumentMetadata(
        ref=SourceDocumentRef(commit.repo, path=path),
        source=Source.CODE,
        title=path,
        permalink=commit.permalink(path),
        author_login=None,
        created_at=None,
        updated_at=None,
        version=commit.sha,
        state=DocumentState.CURRENT,
    )
    return SourceDocument(metadata, text)
