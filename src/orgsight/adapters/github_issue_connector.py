"""Reading a repo's issues from GitHub as SourceDocuments, one per issue."""

from collections.abc import Iterator
from typing import Any, override

from githubkit import GitHub

from orgsight.adapters.github_comments import is_bot, people_comments, without_bots
from orgsight.adapters.github_graphql_queries import ISSUE_COMMENTS, ISSUES
from orgsight.adapters.github_graphql_reader import GraphQLReader
from orgsight.adapters.github_item_metadata import item_metadata
from orgsight.ingestion.connector import Connector
from orgsight.ingestion.source_document import Repo, Source, SourceDocument


class GitHubIssueConnector(Connector):
    """Reads every issue of a repo, oldest first, with all its comments."""

    source = Source.ISSUE

    def __init__(self, client: GitHub) -> None:
        self._client = client

    @override
    def read(self, repo: Repo) -> Iterator[SourceDocument]:
        reader = GraphQLReader(self._client, f"issues of {repo}")
        for issue in without_bots(reader.repo_items(repo, ISSUES)):
            yield _document_of(repo, reader.with_whole_connections(issue, ISSUE_COMMENTS))


def issue_document(repo: Repo, issue: dict[str, Any]) -> SourceDocument | None:
    """The issue as a SourceDocument; none for a bot's issue. `issue` holds all its comments."""
    if is_bot(issue["author"]):
        return None
    return _document_of(repo, issue)


def _document_of(repo: Repo, issue: dict[str, Any]) -> SourceDocument:
    metadata = item_metadata(repo, issue, Source.ISSUE)
    return SourceDocument(metadata, issue["body"], people_comments(issue["comments"]["nodes"]))
