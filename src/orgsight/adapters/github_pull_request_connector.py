"""Reading a repo's pull requests from GitHub as SourceDocuments, one per pull request."""

from collections.abc import Iterator
from operator import itemgetter
from typing import Any, override

from githubkit import GitHub

from orgsight.adapters.github_comments import by_people, comment_from, is_bot
from orgsight.adapters.github_graphql_queries import (
    PULL_REQUEST_COMMENTS,
    PULL_REQUESTS_QUERY,
    REVIEW_THREADS,
    REVIEWS,
    THREAD_COMMENTS,
)
from orgsight.adapters.github_graphql_reader import GraphQLReader
from orgsight.adapters.github_item_metadata import item_metadata
from orgsight.ingestion.connector import Connector
from orgsight.ingestion.source_document import (
    Comment,
    Repo,
    ReviewThread,
    ReviewVerdict,
    Source,
    SourceDocument,
)

_PENDING = "PENDING"
# A dismissed review's verdict was withdrawn; the reasoning it gave was not.
_VERDICT_OF_REVIEW_STATE = {
    "APPROVED": ReviewVerdict.APPROVED,
    "CHANGES_REQUESTED": ReviewVerdict.CHANGES_REQUESTED,
    "COMMENTED": ReviewVerdict.COMMENTED,
    "DISMISSED": ReviewVerdict.COMMENTED,
}


class GitHubPullRequestConnector(Connector):
    """Reads every pull request of a repo, oldest first, with all its comments, reviews and
    review threads."""

    source = Source.PULL_REQUEST

    def __init__(self, client: GitHub) -> None:
        self._client = client

    @override
    def read(self, repo: Repo) -> Iterator[SourceDocument]:
        reader = GraphQLReader(self._client, f"pull requests of {repo}")
        variables: dict[str, object] = {"owner": repo.owner, "name": repo.name}
        for page in reader.pages(PULL_REQUESTS_QUERY, variables):
            for pull_request in page["repository"]["pullRequests"]["nodes"]:
                if document := pull_request_document(repo, _completed(reader, pull_request)):
                    yield document


def _completed(reader: GraphQLReader, pull_request: dict[str, Any]) -> dict[str, Any]:
    """The pull request with every node of its connections, and of each thread's comments."""
    threads = reader.whole_connection(pull_request, REVIEW_THREADS)
    return pull_request | {
        "comments": reader.whole_connection(pull_request, PULL_REQUEST_COMMENTS),
        "reviews": reader.whole_connection(pull_request, REVIEWS),
        "reviewThreads": _each_with_all_comments(reader, threads),
    }


def _each_with_all_comments(reader: GraphQLReader, threads: dict[str, Any]) -> dict[str, Any]:
    return threads | {"nodes": [_with_all_comments(reader, thread) for thread in threads["nodes"]]}


def _with_all_comments(reader: GraphQLReader, thread: dict[str, Any]) -> dict[str, Any]:
    return thread | {"comments": reader.whole_connection(thread, THREAD_COMMENTS)}


def pull_request_document(repo: Repo, pull_request: dict[str, Any]) -> SourceDocument | None:
    """The pull request as a SourceDocument; none for a bot's pull request. `pull_request`
    holds all its comments, reviews and review threads, each thread all its comments."""
    if is_bot(pull_request["author"]):
        return None
    return SourceDocument(
        item_metadata(repo, pull_request, Source.PULL_REQUEST),
        pull_request["body"],
        _comments_and_review_summaries(pull_request),
        _review_threads(pull_request["reviewThreads"]["nodes"]),
    )


def _comments_and_review_summaries(pull_request: dict[str, Any]) -> tuple[Comment, ...]:
    """People's comments and review summaries, oldest first. GitHub writes `createdAt` in one
    ISO 8601 UTC form, so its text sorts in time order."""
    comments = [
        (comment["createdAt"], comment_from(comment))
        for comment in by_people(pull_request["comments"]["nodes"])
    ]
    review_summaries = [
        (review["createdAt"], comment_from(review, _VERDICT_OF_REVIEW_STATE[review["state"]]))
        for review in by_people(pull_request["reviews"]["nodes"])
        if _has_a_summary(review)
    ]
    by_time = sorted(comments + review_summaries, key=itemgetter(0))
    return tuple(comment for _created_at, comment in by_time)


def _has_a_summary(review: dict[str, Any]) -> bool:
    """A review with an empty body only carries inline comments, which its thread holds; a
    pending one is not submitted yet."""
    return bool(review["body"]) and review["state"] != _PENDING


def _review_threads(threads: list[dict[str, Any]]) -> tuple[ReviewThread, ...]:
    """Every thread with a comment by a person."""
    return tuple(
        ReviewThread(thread["path"], _diff_hunk(thread), people_comments)
        for thread in threads
        if (people_comments := _people_comments(thread))
    )


def _people_comments(thread: dict[str, Any]) -> tuple[Comment, ...]:
    return tuple(comment_from(comment) for comment in by_people(thread["comments"]["nodes"]))


def _diff_hunk(thread: dict[str, Any]) -> str:
    """The hunk the thread is about, which its first comment holds, whoever wrote it."""
    return thread["comments"]["nodes"][0]["diffHunk"]
