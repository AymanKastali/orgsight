"""Listing the repos the token's user owns and the Sources the token can read in each."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import override

from githubkit import GitHub

from orgsight.adapters.github_code_connector import EMPTY_REPO_STATUS, list_newest_commit
from orgsight.adapters.github_read_failure import GitHubRefusal, ask_github
from orgsight.ingestion.connector import ReadableRepos, RepoAccess
from orgsight.ingestion.source_document import Repo, Source

REPOS_PER_PAGE = 100
ONE_ITEM = 1
EVERY_STATE = "all"
OWNED_BY_THE_USER = "owner"
REPO_LIST_SUBJECT = "the repo list"
# 403 and 404 mean the token cannot read a Source. Any other failure raises instead: reporting
# "not readable" for a network fault would send the builder to fix a token that is fine.
NO_ACCESS = frozenset({403, 404})
ISSUES_TURNED_OFF = 410

type OneItemRequest = Callable[[GitHub, Repo], object]


@dataclass(frozen=True, slots=True)
class _SourceProbe:
    """The cheapest question that shows whether the token can read a Source: one item of it.
    Statuses in `statuses_meaning_empty` mean the Source can be read and holds nothing."""

    source: Source
    request: OneItemRequest
    statuses_meaning_empty: frozenset[int]


SOURCE_PROBES = (
    _SourceProbe(
        Source.CODE,
        list_newest_commit,
        statuses_meaning_empty=frozenset({EMPTY_REPO_STATUS}),
    ),
    _SourceProbe(
        Source.ISSUE,
        lambda client, repo: client.rest.issues.list_for_repo(
            repo.owner, repo.name, state=EVERY_STATE, per_page=ONE_ITEM
        ),
        statuses_meaning_empty=frozenset({ISSUES_TURNED_OFF}),
    ),
    _SourceProbe(
        Source.PULL_REQUEST,
        lambda client, repo: client.rest.pulls.list(
            repo.owner, repo.name, state=EVERY_STATE, per_page=ONE_ITEM
        ),
        statuses_meaning_empty=frozenset(),
    ),
)


class GitHubReadableRepos(ReadableRepos):
    """Forks are left out; archived repos stay, since their code and issues are still knowledge.
    Each Source is probed rather than read from the repo list's `permissions`, which describe
    the user, not what a fine-grained token was granted."""

    def __init__(self, client: GitHub) -> None:
        self._client = client

    @override
    def list_repos(self) -> list[RepoAccess]:
        return [RepoAccess(repo, self._readable_sources(repo)) for repo in self._owned_repos()]

    def _owned_repos(self) -> list[Repo]:
        listed = ask_github(
            REPO_LIST_SUBJECT,
            lambda: list(
                self._client.rest.paginate(
                    self._client.rest.repos.list_for_authenticated_user,
                    affiliation=OWNED_BY_THE_USER,
                    per_page=REPOS_PER_PAGE,
                )
            ),
        )
        return [Repo.parse(repo.full_name) for repo in listed if not repo.fork]

    def _readable_sources(self, repo: Repo) -> frozenset[Source]:
        return frozenset(probe.source for probe in SOURCE_PROBES if self._can_read(probe, repo))

    def _can_read(self, probe: _SourceProbe, repo: Repo) -> bool:
        """Only the status matters, so the answer's body is never parsed."""
        answer = ask_github(
            f"{probe.source} access of {repo}",
            lambda: probe.request(self._client, repo),
            expected_refusals=probe.statuses_meaning_empty | NO_ACCESS,
        )
        return not _means_no_access(answer)


def _means_no_access(answer: object) -> bool:
    return isinstance(answer, GitHubRefusal) and answer.status in NO_ACCESS
