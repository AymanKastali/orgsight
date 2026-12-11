import time
from typing import Any

import httpx2
import pytest

from orgsight.adapters.github_read_failure import GitHubRefusal, ask_github
from orgsight.ingestion.connector import SourceReadFailed
from tests.adapters.fake_github import (
    Answer,
    FakeGitHub,
    assert_holds_no_token_or_url,
    bytes_answer,
    failing_with,
    json_answer,
    recorded,
    refusal,
)

COMMITS = "/repos/pallets/markupsafe/commits"
LONG_WAIT = {"retry-after": "600"}
SUBJECT = "code of pallets/markupsafe"
QUERY = "query { viewer { login } }"


def ask(answer: Answer, expected_refusals: frozenset[int] = frozenset()) -> Any:
    github = FakeGitHub({COMMITS: answer})
    return ask_github(
        SUBJECT,
        lambda: (
            github.client.rest.repos.list_commits("pallets", "markupsafe", per_page=1).parsed_data
        ),
        expected_refusals=expected_refusals,
    )


def test_the_answer_of_the_request_is_returned():
    [commit] = ask(json_answer(200, recorded("commits_page.json")))

    assert commit.sha == recorded("commits_page.json")[0]["sha"]


def test_an_expected_error_status_is_returned_as_a_refusal():
    assert ask(refusal(409), expected_refusals=frozenset({409})) == GitHubRefusal(409)


@pytest.mark.parametrize(
    ("answer", "cause"),
    [
        (refusal(404), "404"),
        (refusal(401), "401"),
        (refusal(500), "500"),
        (failing_with(httpx2.ReadTimeout("timed out")), "timed out"),
        (failing_with(httpx2.ConnectError("no route")), "network"),
        (bytes_answer(b"<html>"), "could not be read"),
        (json_answer(200, [{"sha": 1}]), "could not be read"),
    ],
)
@pytest.mark.usefixtures("waits")
def test_anything_else_fails_the_read_in_our_own_words(answer, cause):
    with pytest.raises(SourceReadFailed) as failure:
        ask(answer)

    assert SUBJECT in str(failure.value)
    assert cause in str(failure.value)
    assert_holds_no_token_or_url(failure.value)


@pytest.mark.usefixtures("waits")
def test_a_rate_limit_is_never_an_expected_refusal():
    with pytest.raises(SourceReadFailed, match="rate limit"):
        ask(refusal(403, LONG_WAIT), expected_refusals=frozenset({403}))


@pytest.mark.usefixtures("waits")
def test_a_rate_limit_failure_says_when_the_limit_resets():
    with pytest.raises(SourceReadFailed, match="10 minutes"):
        ask(refusal(429, LONG_WAIT))


def test_a_refused_query_names_the_error_codes_and_not_githubs_message():
    errors = [
        {
            "type": "NOT_FOUND",
            "message": "Could not resolve to a Repository with the name 'o/secret-repo'.",
        },
        {"message": "no type given"},
    ]
    github = FakeGitHub({"/graphql": json_answer(200, {"data": None, "errors": errors})})

    with pytest.raises(SourceReadFailed) as failure:
        ask_github("issues of o/secret-repo", lambda: github.client.graphql.request(QUERY, {}))

    assert (
        str(failure.value)
        == "issues of o/secret-repo: GitHub refused the query (NOT_FOUND, UNKNOWN)"
    )
    assert_holds_no_token_or_url(failure.value)


def test_an_answer_that_cannot_be_paged_says_so():
    answer = {"data": {"repository": {"issues": {"nodes": []}}}}
    github = FakeGitHub({"/graphql": json_answer(200, answer)})

    with pytest.raises(SourceReadFailed, match="issues of o/n: GitHub's answer could not be paged"):
        ask_github(
            "issues of o/n", lambda: next(github.client.graphql.paginate(QUERY, variables={}))
        )


def test_a_graphql_rate_limit_fails_with_its_reset_time_without_waiting(waits):
    errors = [{"type": "RATE_LIMITED", "message": "limit"}]
    reset_in_ten_minutes = {"x-ratelimit-reset": str(int(time.time()) + 600)}
    github = FakeGitHub(
        {"/graphql": json_answer(200, {"data": None, "errors": errors}, reset_in_ten_minutes)}
    )

    with pytest.raises(SourceReadFailed, match="rate limit reached, resets in about 10 minutes"):
        ask_github("issues of o/n", lambda: github.client.graphql.request(QUERY, {}))

    assert waits == []
    assert len(github.requests) == 1
