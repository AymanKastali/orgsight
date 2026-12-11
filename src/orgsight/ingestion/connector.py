"""Ports for reading Sources from GitHub."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

from orgsight.ingestion.source_document import Repo, Source, SourceDocument


class SourceReadFailed(Exception):
    """GitHub could not be read: an error status, a timeout, a network error, or an answer that
    cannot be read. The message names what was read and the cause in our own words; it never
    holds a URL, a header or a response body, and the exception chains to nothing, because
    the request it came from carries the token."""


class Connector(Protocol):
    """Reads one Source of a repo and emits its SourceDocuments."""

    source: Source

    def read(self, repo: Repo) -> Iterator[SourceDocument]: ...


@dataclass(frozen=True, slots=True)
class RepoAccess:
    """A repo and the Sources the GitHub token can read in it."""

    repo: Repo
    readable_sources: frozenset[Source]


class ReadableRepos(Protocol):
    """Lists the repos the GitHub token can see and what it can read in each."""

    def list_repos(self) -> list[RepoAccess]: ...
