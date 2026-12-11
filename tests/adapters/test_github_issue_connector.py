import copy

import pytest

from orgsight.adapters.github_issue_connector import GitHubIssueConnector, issue_document
from orgsight.ingestion.connector import SourceReadFailed
from orgsight.ingestion.source_document import Source
from tests.adapters.fake_github import FakeGitHub, in_turn, json_answer, recorded
from tests.ingestion.builders import REPO

RECORDED_ISSUES = recorded("issues_page.json")["data"]["repository"]["issues"]["nodes"]
FIRST_ISSUE, SECOND_ISSUE, ISSUE_WITH_TWO_COMMENTS = RECORDED_ISSUES[:3]


def an_issues_page(issues, *, has_next_page):
    page_info = {"hasNextPage": has_next_page, "endCursor": "page-end"}
    return {"data": {"repository": {"issues": {"nodes": issues, "pageInfo": page_info}}}}


def a_github_answering(*answers):
    return FakeGitHub({"/graphql": in_turn(*answers)})


def read(github):
    return list(GitHubIssueConnector(github.client).read(REPO))


def test_the_connector_reads_issues():
    assert GitHubIssueConnector(FakeGitHub({}).client).source is Source.ISSUE


def test_the_connector_reads_every_page_of_issues():
    github = a_github_answering(
        json_answer(200, an_issues_page([FIRST_ISSUE, SECOND_ISSUE], has_next_page=True)),
        json_answer(200, an_issues_page([ISSUE_WITH_TWO_COMMENTS], has_next_page=False)),
    )

    documents = read(github)

    assert documents == [
        issue_document(REPO, issue)
        for issue in (FIRST_ISSUE, SECOND_ISSUE, ISSUE_WITH_TWO_COMMENTS)
    ]
    assert github.graphql_variables_asked()[1]["cursor"] == "page-end"


def test_an_issue_with_more_comments_gets_the_rest_before_it_is_converted():
    long_issue = copy.deepcopy(FIRST_ISSUE)
    long_issue["comments"]["pageInfo"] = {"hasNextPage": True, "endCursor": "comments-end"}
    rest = {
        "data": {
            "node": {
                "comments": {
                    "nodes": [SECOND_ISSUE["comments"]["nodes"][0]],
                    "pageInfo": {"hasNextPage": False, "endCursor": "rest-end"},
                }
            }
        }
    }
    github = a_github_answering(
        json_answer(200, an_issues_page([long_issue], has_next_page=False)),
        json_answer(200, rest),
    )

    [document] = read(github)

    assert document.comments[-1].permalink == SECOND_ISSUE["comments"]["nodes"][0]["url"]
    assert len(document.comments) == len(FIRST_ISSUE["comments"]["nodes"]) + 1
    assert github.graphql_variables_asked()[1] == {"id": long_issue["id"], "cursor": "comments-end"}


def test_a_repo_github_cannot_find_raises_source_read_failed():
    errors = [{"type": "NOT_FOUND", "message": "Could not resolve to a Repository."}]
    github = a_github_answering(json_answer(200, {"data": None, "errors": errors}))

    with pytest.raises(SourceReadFailed, match="^issues of pallets/markupsafe"):
        read(github)


def test_a_bots_issue_is_skipped_before_its_comments_are_followed():
    bots_issue = copy.deepcopy(FIRST_ISSUE)
    bots_issue["author"] = {"__typename": "Bot", "login": "dependabot"}
    bots_issue["comments"]["pageInfo"] = {"hasNextPage": True, "endCursor": "comments-end"}
    github = a_github_answering(
        json_answer(200, an_issues_page([bots_issue, SECOND_ISSUE], has_next_page=False))
    )

    assert read(github) == [issue_document(REPO, SECOND_ISSUE)]
    assert len(github.requests) == 1
