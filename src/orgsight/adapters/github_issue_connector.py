"""Reading a repo's issues from GitHub as SourceDocuments, one per issue."""

from collections.abc import Iterator
from datetime import datetime
from typing import Any, override

from githubkit import GitHub

from orgsight.adapters.github_comments import comment_from, is_bot
from orgsight.adapters.github_graphql_queries import ISSUE_COMMENTS, ISSUES_QUERY
from orgsight.adapters.github_graphql_reader import GraphQLReader
from orgsight.ingestion.connector import Connector
from orgsight.ingestion.source_document import (
    DocumentMetadata,
    DocumentState,
    Repo,
    Source,
    SourceDocument,
    SourceDocumentRef,
)


class GitHubIssueConnector(Connector):
    """Reads every issue of a repo, oldest first, with all its comments."""

    source = Source.ISSUE

    def __init__(self, client: GitHub) -> None:
        self._client = client

    @override
    def read(self, repo: Repo) -> Iterator[SourceDocument]:
        reader = GraphQLReader(self._client, f"issues of {repo}")
        variables: dict[str, object] = {"owner": repo.owner, "name": repo.name}
        for page in reader.pages(ISSUES_QUERY, variables):
            for issue in page["repository"]["issues"]["nodes"]:
                if document := issue_document(repo, _with_all_comments(reader, issue)):
                    yield document


def _with_all_comments(reader: GraphQLReader, issue: dict[str, Any]) -> dict[str, Any]:
    return issue | {"comments": {"nodes": reader.all_nodes(issue, ISSUE_COMMENTS)}}


def issue_document(repo: Repo, issue: dict[str, Any]) -> SourceDocument | None:
    """The issue as a SourceDocument; none for a bot's issue. `issue` holds all its comments."""
    if is_bot(issue["author"]):
        return None
    comments = tuple(
        comment_from(comment)
        for comment in issue["comments"]["nodes"]
        if not is_bot(comment["author"])
    )
    return SourceDocument(_issue_metadata(repo, issue), issue["body"], comments)


def _issue_metadata(repo: Repo, issue: dict[str, Any]) -> DocumentMetadata:
    author = issue["author"]
    return DocumentMetadata(
        ref=SourceDocumentRef(repo, number=issue["number"]),
        source=Source.ISSUE,
        title=issue["title"],
        permalink=issue["url"],
        author_login=None if author is None else author["login"],
        created_at=datetime.fromisoformat(issue["createdAt"]),
        updated_at=datetime.fromisoformat(issue["updatedAt"]),
        version=issue["updatedAt"],
        state=DocumentState(issue["state"].lower()),
    )
