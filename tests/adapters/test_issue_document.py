import copy
from datetime import UTC, datetime

from orgsight.adapters.github_issue_connector import issue_document
from orgsight.ingestion.source_document import Comment, DocumentState, Source, SourceDocumentRef
from tests.adapters.fake_github import recorded
from tests.ingestion.builders import REPO

RECORDED_ISSUES = recorded("issues_page.json")["data"]["repository"]["issues"]["nodes"]
ISSUE_WITH_TWO_COMMENTS = RECORDED_ISSUES[1]
ISSUE_WITHOUT_COMMENT = RECORDED_ISSUES[3]


def edited_copy_of(issue):
    return copy.deepcopy(issue)


def document_of(issue):
    document = issue_document(REPO, issue)
    assert document is not None
    return document


def test_an_issue_holds_its_title_body_and_comments_in_order():
    issue = ISSUE_WITH_TWO_COMMENTS

    document = document_of(issue)

    assert document.metadata.ref == SourceDocumentRef(REPO, number=issue["number"])
    assert document.metadata.source is Source.ISSUE
    assert document.metadata.title == issue["title"]
    assert document.metadata.permalink == issue["url"]
    assert document.metadata.author_login == issue["author"]["login"]
    assert document.body == issue["body"]
    assert document.comments == tuple(
        Comment(comment["author"]["login"], comment["body"], comment["url"])
        for comment in issue["comments"]["nodes"]
    )
    assert len(document.comments) == 2


def test_an_issues_version_is_when_it_was_last_updated():
    document = document_of(ISSUE_WITH_TWO_COMMENTS)

    assert document.metadata.version == ISSUE_WITH_TWO_COMMENTS["updatedAt"]
    assert document.metadata.updated_at == datetime.fromisoformat(
        ISSUE_WITH_TWO_COMMENTS["updatedAt"]
    )
    assert document.metadata.updated_at.tzinfo is UTC
    assert document.metadata.created_at == datetime.fromisoformat(
        ISSUE_WITH_TWO_COMMENTS["createdAt"]
    )


def test_an_open_issue_is_open_and_a_closed_one_closed():
    assert ISSUE_WITH_TWO_COMMENTS["state"] == "CLOSED"
    reopened = edited_copy_of(ISSUE_WITH_TWO_COMMENTS)
    reopened["state"] = "OPEN"

    assert document_of(ISSUE_WITH_TWO_COMMENTS).metadata.state is DocumentState.CLOSED
    assert document_of(reopened).metadata.state is DocumentState.OPEN


def test_a_comment_by_a_bot_type_is_skipped():
    issue = edited_copy_of(ISSUE_WITH_TWO_COMMENTS)
    issue["comments"]["nodes"][0]["author"] = {"__typename": "Bot", "login": "dependabot"}

    document = document_of(issue)

    assert [comment.permalink for comment in document.comments] == [
        issue["comments"]["nodes"][1]["url"]
    ]


def test_a_comment_by_a_login_ending_in_bot_is_skipped():
    issue = edited_copy_of(ISSUE_WITH_TWO_COMMENTS)
    issue["comments"]["nodes"][0]["author"] = {"__typename": "User", "login": "renovate[bot]"}

    document = document_of(issue)

    assert [comment.permalink for comment in document.comments] == [
        issue["comments"]["nodes"][1]["url"]
    ]


def test_a_deleted_users_comment_is_kept_as_ghost():
    issue = edited_copy_of(ISSUE_WITH_TWO_COMMENTS)
    issue["comments"]["nodes"][0]["author"] = None

    document = document_of(issue)

    assert document.comments[0].author_login == "ghost"
    assert document.comments[0].text == issue["comments"]["nodes"][0]["body"]


def test_a_deleted_users_issue_has_no_author_login():
    issue = edited_copy_of(ISSUE_WITH_TWO_COMMENTS)
    issue["author"] = None

    assert document_of(issue).metadata.author_login is None


def test_a_bots_issue_gives_no_document():
    issue = edited_copy_of(ISSUE_WITH_TWO_COMMENTS)
    issue["author"] = {"__typename": "Bot", "login": "dependabot"}

    assert issue_document(REPO, issue) is None


def test_an_issue_without_a_body_has_an_empty_one():
    issue = edited_copy_of(ISSUE_WITHOUT_COMMENT)
    issue["body"] = ""

    document = document_of(issue)

    assert document.body == ""
    assert document.comments == ()
