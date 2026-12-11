"""Reading a repo's pull requests from GitHub as SourceDocuments, one per pull request."""

from collections.abc import Iterator
from operator import itemgetter
from typing import Any, override

from githubkit import GitHub

from orgsight.adapters.github_comments import (
    comment_from,
    is_bot,
    people_comments,
    without_bots,
)
from orgsight.adapters.github_graphql_queries import (
    PULL_REQUEST_COMMENTS,
    PULL_REQUESTS,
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
# A dismissed review's verdict was withdrawn; the reasoning it gave was not. A state GitHub
# adds later reads as COMMENTED, the verdict that claims nothing.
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
        for pull_request in without_bots(reader.repo_items(repo, PULL_REQUESTS)):
            yield _document_of(repo, _completed(reader, pull_request))


def _completed(reader: GraphQLReader, pull_request: dict[str, Any]) -> dict[str, Any]:
    """The pull request with every node of its connections, then of each thread's comments."""
    completed = reader.with_whole_connections(
        pull_request, PULL_REQUEST_COMMENTS, REVIEWS, REVIEW_THREADS
    )
    threads = completed["reviewThreads"]
    whole_threads = [
        reader.with_whole_connections(thread, THREAD_COMMENTS) for thread in threads["nodes"]
    ]
    return completed | {"reviewThreads": threads | {"nodes": whole_threads}}


def pull_request_document(repo: Repo, pull_request: dict[str, Any]) -> SourceDocument | None:
    """The pull request as a SourceDocument; none for a bot's pull request. `pull_request`
    holds all its comments, reviews and review threads, each thread all its comments."""
    if is_bot(pull_request["author"]):
        return None
    return _document_of(repo, pull_request)


def _document_of(repo: Repo, pull_request: dict[str, Any]) -> SourceDocument:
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
        for comment in without_bots(pull_request["comments"]["nodes"])
    ]
    review_summaries = [
        (review["createdAt"], comment_from(review, _verdict(review)))
        for review in without_bots(pull_request["reviews"]["nodes"])
        if _has_a_summary(review)
    ]
    by_time = sorted(comments + review_summaries, key=itemgetter(0))
    return tuple(comment for _, comment in by_time)


def _has_a_summary(review: dict[str, Any]) -> bool:
    """A review with an empty body only carries inline comments, which its thread holds; a
    pending one is not submitted yet."""
    return bool(review["body"].strip()) and review["state"] != _PENDING


def _verdict(review: dict[str, Any]) -> ReviewVerdict:
    return _VERDICT_OF_REVIEW_STATE.get(review["state"], ReviewVerdict.COMMENTED)


def _review_threads(threads: list[dict[str, Any]]) -> tuple[ReviewThread, ...]:
    """Every thread with a submitted comment by a person."""
    return tuple(
        ReviewThread(thread["path"], _diff_hunk(thread), comments)
        for thread in threads
        if (comments := people_comments(_submitted(thread["comments"]["nodes"])))
    )


def _submitted(comments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Leaves out the inline comments of a pending review, which only its author can see."""
    return [comment for comment in comments if comment["state"] != _PENDING]


def _diff_hunk(thread: dict[str, Any]) -> str:
    """The hunk the thread is about, which its first comment holds, whoever wrote it."""
    return thread["comments"]["nodes"][0]["diffHunk"]
