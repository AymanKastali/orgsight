import logging

import pytest
from githubkit.exception import RateLimitExceeded, RequestFailed

from orgsight.adapters.github_client import REQUEST_TIMEOUT_SECONDS, github_client
from tests.adapters.fake_github import A_TOKEN, FakeGitHub, in_turn, json_answer, refusal

COMMITS = "/repos/pallets/markupsafe/commits"
SHORT_WAIT = {"retry-after": "30"}
LONG_WAIT = {"retry-after": "600"}


def newest_commit(github: FakeGitHub) -> object:
    return github.client.rest.repos.list_commits("pallets", "markupsafe", per_page=1)


def test_requests_time_out():
    assert github_client(A_TOKEN).config.timeout.read == REQUEST_TIMEOUT_SECONDS


def test_a_server_error_is_retried_three_times(waits):
    github = FakeGitHub({COMMITS: refusal(500)})

    with pytest.raises(RequestFailed):
        newest_commit(github)

    assert len(github.requests) == 4
    assert waits == [1.0, 4.0, 9.0]


def test_a_short_rate_limit_wait_is_retried_once(waits):
    github = FakeGitHub({COMMITS: in_turn(refusal(403, SHORT_WAIT), json_answer(200, []))})

    newest_commit(github)

    assert waits == [30.0]


@pytest.mark.usefixtures("waits")
def test_a_second_rate_limit_in_a_row_is_not_retried():
    github = FakeGitHub({COMMITS: refusal(403, SHORT_WAIT)})

    with pytest.raises(RateLimitExceeded):
        newest_commit(github)

    assert len(github.requests) == 2


def test_a_long_rate_limit_wait_is_not_slept_through(waits):
    github = FakeGitHub({COMMITS: refusal(429, LONG_WAIT)})

    with pytest.raises(RateLimitExceeded):
        newest_commit(github)

    assert waits == []
    assert len(github.requests) == 1


def test_a_wait_of_exactly_the_longest_allowed_is_retried(waits):
    github = FakeGitHub(
        {COMMITS: in_turn(refusal(403, {"retry-after": "60"}), json_answer(200, []))}
    )

    newest_commit(github)

    assert waits == [60.0]


@pytest.mark.usefixtures("waits")
def test_no_log_line_holds_a_url(caplog):
    caplog.set_level(logging.DEBUG)
    github = FakeGitHub({COMMITS: refusal(500)})

    with pytest.raises(RequestFailed):
        newest_commit(github)

    assert [record.getMessage() for record in caplog.records if "http" in record.getMessage()] == []
