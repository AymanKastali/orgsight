from typing import Any

import httpx2
import pytest

from orgsight.adapters.github_readable_repos import GitHubReadableRepos
from orgsight.ingestion.connector import RepoAccess, SourceReadFailed
from orgsight.ingestion.source_document import Repo, Source
from tests.adapters.fake_github import (
    Answer,
    FakeGitHub,
    assert_holds_no_token_or_url,
    failing_with,
    in_turn,
    json_answer,
    recorded,
    refusal,
)

USER_REPOS = "/user/repos"
ALL_SOURCES = frozenset({Source.CODE, Source.ISSUE, Source.PULL_REQUEST})
LONG_WAIT = {"retry-after": "600"}
NEXT_PAGE = {
    "link": '<https://api.github.com/user/repos?affiliation=owner&per_page=100&page=2>; rel="next"'
}
OK = json_answer(200, [])


def a_repo_page(**edits_of_the_first_repo: object) -> list[dict[str, Any]]:
    """The recorded page of two public repos, with values of its first repo replaced."""
    page = recorded("repos_page.json")
    page[0] |= edits_of_the_first_repo
    return page


def repos_in(page: list[dict[str, Any]]) -> list[Repo]:
    return [Repo(repo["owner"]["login"], repo["name"]) for repo in page]


def probes_of(
    repo: Repo, code: Answer = OK, issues: Answer = OK, pulls: Answer = OK
) -> dict[str, Answer]:
    return {
        f"/repos/{repo}/commits": code,
        f"/repos/{repo}/issues": issues,
        f"/repos/{repo}/pulls": pulls,
    }


def a_github_listing(
    page: list[dict[str, Any]], first_repo_probes: dict[str, Answer] | None = None
) -> FakeGitHub:
    first, second = repos_in(page)
    return FakeGitHub(
        {USER_REPOS: json_answer(200, page)}
        | probes_of(second)
        | (first_repo_probes or probes_of(first))
    )


def test_each_owned_repo_is_listed_with_every_source_the_token_reads():
    page = a_repo_page()

    listed = GitHubReadableRepos(a_github_listing(page).client).list_repos()

    assert listed == [RepoAccess(repo, ALL_SOURCES) for repo in repos_in(page)]


def test_only_repos_the_user_owns_are_asked_for_a_hundred_per_page():
    github = a_github_listing(a_repo_page())

    GitHubReadableRepos(github.client).list_repos()

    assert github.requests[0].url.params["affiliation"] == "owner"
    assert github.requests[0].url.params["per_page"] == "100"


def test_each_probe_asks_for_one_item():
    github = a_github_listing(a_repo_page())

    GitHubReadableRepos(github.client).list_repos()

    assert all(request.url.params["per_page"] == "1" for request in github.requests[1:])


def test_issues_and_pull_requests_are_probed_in_every_state():
    github = a_github_listing(a_repo_page())

    GitHubReadableRepos(github.client).list_repos()

    probes = [
        request for request in github.requests if request.url.path.endswith(("issues", "pulls"))
    ]
    assert len(probes) == 4
    assert all(request.url.params["state"] == "all" for request in probes)


def test_a_fork_is_left_out():
    page = a_repo_page(fork=True)
    _, second = repos_in(page)

    listed = GitHubReadableRepos(a_github_listing(page).client).list_repos()

    assert [access.repo for access in listed] == [second]


def test_an_archived_repo_stays():
    page = a_repo_page(archived=True)

    assert len(GitHubReadableRepos(a_github_listing(page).client).list_repos()) == 2


def test_a_second_page_is_read():
    first_page = a_repo_page()
    second_page = [
        repo | {"name": repo["name"] + "-two", "full_name": repo["full_name"] + "-two"}
        for repo in a_repo_page()
    ]
    answers = {
        USER_REPOS: in_turn(json_answer(200, first_page, NEXT_PAGE), json_answer(200, second_page))
    }
    for repo in repos_in(first_page) + repos_in(second_page):
        answers |= probes_of(repo)

    listed = GitHubReadableRepos(FakeGitHub(answers).client).list_repos()

    assert [access.repo for access in listed] == repos_in(first_page) + repos_in(second_page)


@pytest.mark.parametrize("status", [403, 404])
@pytest.mark.parametrize(
    ("probe", "source"),
    [("code", Source.CODE), ("issues", Source.ISSUE), ("pulls", Source.PULL_REQUEST)],
)
def test_a_refused_probe_removes_only_its_source(status, probe, source):
    page = a_repo_page()
    first, _ = repos_in(page)
    github = a_github_listing(page, probes_of(first, **{probe: refusal(status)}))

    [first_access, second_access] = GitHubReadableRepos(github.client).list_repos()

    assert first_access.readable_sources == ALL_SOURCES - {source}
    assert second_access.readable_sources == ALL_SOURCES


@pytest.mark.parametrize(
    "probes",
    [{"code": refusal(409)}, {"issues": refusal(410)}],
    ids=["an empty repo", "issues turned off"],
)
def test_nothing_to_read_still_counts_as_readable(probes):
    page = a_repo_page()
    first, _ = repos_in(page)
    github = a_github_listing(page, probes_of(first, **probes))

    assert GitHubReadableRepos(github.client).list_repos()[0].readable_sources == ALL_SOURCES


@pytest.mark.usefixtures("waits")
@pytest.mark.parametrize(
    "probes",
    [
        {"code": refusal(500)},
        {"issues": refusal(401)},
        {"pulls": refusal(409)},
        {"code": refusal(410)},
        {"issues": refusal(403, LONG_WAIT)},
        {"pulls": failing_with(httpx2.ReadTimeout("timed out"))},
    ],
    ids=["500", "401", "409 on pulls", "410 on code", "rate limited", "timeout"],
)
def test_a_probe_that_fails_is_never_reported_as_unreadable(probes):
    page = a_repo_page()
    first, _ = repos_in(page)
    github = a_github_listing(page, probes_of(first, **probes))

    with pytest.raises(SourceReadFailed) as failure:
        GitHubReadableRepos(github.client).list_repos()

    assert str(first) in str(failure.value)
    assert_holds_no_token_or_url(failure.value)


@pytest.mark.parametrize(
    "answer", [refusal(401), json_answer(200, [{"name": "trimmed"}])], ids=["401", "unparseable"]
)
def test_a_repo_list_that_cannot_be_read_fails(answer):
    with pytest.raises(SourceReadFailed, match="repo list"):
        GitHubReadableRepos(FakeGitHub({USER_REPOS: answer}).client).list_repos()
