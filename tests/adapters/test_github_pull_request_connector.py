import copy

import pytest

from orgsight.adapters.github_pull_request_connector import (
    GitHubPullRequestConnector,
    pull_request_document,
)
from orgsight.ingestion.connector import SourceReadFailed
from orgsight.ingestion.source_document import Source
from tests.adapters.fake_github import FakeGitHub, in_turn, json_answer, recorded
from tests.ingestion.builders import REPO

RECORDED_PULL_REQUESTS = recorded("pull_requests_page.json")["data"]["repository"]["pullRequests"][
    "nodes"
]
MERGED_PULL_REQUEST, BOTS_PULL_REQUEST, PULL_REQUEST_WITH_THREADS = RECORDED_PULL_REQUESTS


def a_pull_requests_page(pull_requests, *, has_next_page):
    page_info = {"hasNextPage": has_next_page, "endCursor": "page-end"}
    connection = {"nodes": pull_requests, "pageInfo": page_info}
    return {"data": {"repository": {"pullRequests": connection}}}


def the_rest_of(connection_name, nodes):
    page_info = {"hasNextPage": False, "endCursor": "rest-end"}
    return {"data": {"node": {connection_name: {"nodes": nodes, "pageInfo": page_info}}}}


def with_a_next_page(connection, end_cursor):
    connection["pageInfo"] = {"hasNextPage": True, "endCursor": end_cursor}


def a_github_answering(*answers):
    return FakeGitHub({"/graphql": in_turn(*answers)})


def read(github):
    return list(GitHubPullRequestConnector(github.client).read(REPO))


def test_the_connector_reads_pull_requests():
    assert GitHubPullRequestConnector(FakeGitHub({}).client).source is Source.PULL_REQUEST


def test_the_connector_reads_every_page_of_pull_requests():
    github = a_github_answering(
        json_answer(
            200, a_pull_requests_page([MERGED_PULL_REQUEST, BOTS_PULL_REQUEST], has_next_page=True)
        ),
        json_answer(200, a_pull_requests_page([PULL_REQUEST_WITH_THREADS], has_next_page=False)),
    )

    documents = read(github)

    assert documents == [
        pull_request_document(REPO, pull_request)
        for pull_request in (MERGED_PULL_REQUEST, PULL_REQUEST_WITH_THREADS)
    ]
    assert github.graphql_variables_asked()[1]["cursor"] == "page-end"


def test_a_pull_request_with_more_comments_and_reviews_gets_the_rest_of_them():
    long_pull_request = copy.deepcopy(MERGED_PULL_REQUEST)
    with_a_next_page(long_pull_request["comments"], "comments-end")
    with_a_next_page(long_pull_request["reviews"], "reviews-end")
    later_comment = PULL_REQUEST_WITH_THREADS["comments"]["nodes"][0]
    review_with_a_body = PULL_REQUEST_WITH_THREADS["reviews"]["nodes"][2]
    github = a_github_answering(
        json_answer(200, a_pull_requests_page([long_pull_request], has_next_page=False)),
        json_answer(200, the_rest_of("comments", [later_comment])),
        json_answer(200, the_rest_of("reviews", [review_with_a_body])),
    )

    [document] = read(github)

    assert [comment.permalink for comment in document.comments][-2:] == [
        later_comment["url"],
        review_with_a_body["url"],
    ]
    assert github.graphql_variables_asked()[1:] == [
        {"id": long_pull_request["id"], "cursor": "comments-end"},
        {"id": long_pull_request["id"], "cursor": "reviews-end"},
    ]


def test_a_long_thread_gets_the_rest_of_its_comments():
    long_pull_request = copy.deepcopy(MERGED_PULL_REQUEST)
    [thread] = long_pull_request["reviewThreads"]["nodes"]
    first_page_comments = list(thread["comments"]["nodes"])
    with_a_next_page(thread["comments"], "thread-end")
    later_comment = PULL_REQUEST_WITH_THREADS["reviewThreads"]["nodes"][0]["comments"]["nodes"][0]
    github = a_github_answering(
        json_answer(200, a_pull_requests_page([long_pull_request], has_next_page=False)),
        json_answer(200, the_rest_of("comments", [later_comment])),
    )

    [document] = read(github)

    [read_thread] = document.review_threads
    assert [comment.permalink for comment in read_thread.comments] == [
        comment["url"] for comment in (*first_page_comments, later_comment)
    ]
    assert github.graphql_variables_asked()[1] == {"id": thread["id"], "cursor": "thread-end"}


def test_a_pull_request_with_more_threads_gets_the_rest_of_them():
    long_pull_request = copy.deepcopy(MERGED_PULL_REQUEST)
    with_a_next_page(long_pull_request["reviewThreads"], "threads-end")
    later_thread = PULL_REQUEST_WITH_THREADS["reviewThreads"]["nodes"][0]
    github = a_github_answering(
        json_answer(200, a_pull_requests_page([long_pull_request], has_next_page=False)),
        json_answer(200, the_rest_of("reviewThreads", [later_thread])),
    )

    [document] = read(github)

    assert [thread.path for thread in document.review_threads] == [
        MERGED_PULL_REQUEST["reviewThreads"]["nodes"][0]["path"],
        later_thread["path"],
    ]
    assert github.graphql_variables_asked()[1] == {
        "id": long_pull_request["id"],
        "cursor": "threads-end",
    }


def test_a_repo_github_cannot_find_raises_source_read_failed():
    errors = [{"type": "NOT_FOUND", "message": "Could not resolve to a Repository."}]
    github = a_github_answering(json_answer(200, {"data": None, "errors": errors}))

    with pytest.raises(SourceReadFailed, match="^pull requests of pallets/markupsafe"):
        read(github)


def test_a_bots_pull_request_is_skipped_before_its_connections_are_followed():
    bots_pull_request = copy.deepcopy(BOTS_PULL_REQUEST)
    with_a_next_page(bots_pull_request["comments"], "comments-end")
    github = a_github_answering(
        json_answer(
            200, a_pull_requests_page([bots_pull_request, MERGED_PULL_REQUEST], has_next_page=False)
        )
    )

    assert read(github) == [pull_request_document(REPO, MERGED_PULL_REQUEST)]
    assert len(github.requests) == 1
