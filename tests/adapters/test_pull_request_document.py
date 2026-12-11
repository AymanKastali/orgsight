import copy
from datetime import datetime

from orgsight.adapters.github_pull_request_connector import pull_request_document
from orgsight.ingestion.source_document import (
    Comment,
    DocumentState,
    ReviewThread,
    ReviewVerdict,
    Source,
    SourceDocumentRef,
)
from tests.adapters.fake_github import recorded
from tests.ingestion.builders import REPO

RECORDED_PULL_REQUESTS = recorded("pull_requests_page.json")["data"]["repository"]["pullRequests"][
    "nodes"
]
MERGED_PULL_REQUEST_WITH_A_THREAD = RECORDED_PULL_REQUESTS[0]  # #418
BOTS_CLOSED_PULL_REQUEST = RECORDED_PULL_REQUESTS[1]  # #420, by dependabot
OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY = RECORDED_PULL_REQUESTS[2]  # #438
REVIEW_WITH_A_BODY = 2  # index in #438's reviews
THREAD_OF_THREE_COMMENTS = 2  # index in #438's review threads
A_BOT = {"__typename": "Bot", "login": "dependabot"}


def edited_copy_of(pull_request):
    return copy.deepcopy(pull_request)


def document_of(pull_request):
    document = pull_request_document(REPO, pull_request)
    assert document is not None
    return document


def comment_of(node, verdict=None):
    return Comment(node["author"]["login"], node["body"], node["url"], verdict)


def test_a_pull_request_holds_its_title_body_and_metadata():
    pull_request = OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY

    document = document_of(pull_request)

    assert document.metadata.ref == SourceDocumentRef(REPO, number=pull_request["number"])
    assert document.metadata.source is Source.PULL_REQUEST
    assert document.metadata.title == pull_request["title"]
    assert document.metadata.permalink == pull_request["url"]
    assert document.metadata.author_login == pull_request["author"]["login"]
    assert document.metadata.version == pull_request["updatedAt"]
    assert document.metadata.updated_at == datetime.fromisoformat(pull_request["updatedAt"])
    assert document.metadata.state is DocumentState.OPEN
    assert document.body == pull_request["body"]


def test_a_merged_pull_request_is_merged():
    assert MERGED_PULL_REQUEST_WITH_A_THREAD["state"] == "MERGED"

    assert document_of(MERGED_PULL_REQUEST_WITH_A_THREAD).metadata.state is DocumentState.MERGED


def test_a_closed_unmerged_pull_request_is_closed():
    # The recorded page's only closed, unmerged pull requests are bots': #438 is closed here.
    closed = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    closed["state"] = "CLOSED"

    assert document_of(closed).metadata.state is DocumentState.CLOSED


def test_a_review_thread_keeps_its_path_hunk_and_comments():
    pull_request = MERGED_PULL_REQUEST_WITH_A_THREAD
    [thread] = pull_request["reviewThreads"]["nodes"]
    thread_comments = thread["comments"]["nodes"]

    document = document_of(pull_request)

    assert document.review_threads == (
        ReviewThread(
            thread["path"],
            thread_comments[0]["diffHunk"],
            tuple(comment_of(comment) for comment in thread_comments),
        ),
    )
    assert len(document.review_threads[0].comments) == 3


def test_every_review_thread_is_kept_in_order():
    pull_request = OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY

    document = document_of(pull_request)

    assert [thread.path for thread in document.review_threads] == [
        thread["path"] for thread in pull_request["reviewThreads"]["nodes"]
    ]


def test_a_thread_whose_first_comment_is_a_bots_keeps_the_hunk_and_the_people():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    thread = pull_request["reviewThreads"]["nodes"][THREAD_OF_THREE_COMMENTS]
    first, *people = thread["comments"]["nodes"]
    first["author"] = A_BOT
    first["diffHunk"] = "@@ -1 +1 @@\n-the bot's hunk\n+is the thread's"

    document = document_of(pull_request)

    kept = document.review_threads[THREAD_OF_THREE_COMMENTS]
    assert kept.diff_hunk == first["diffHunk"]
    assert kept.comments == tuple(comment_of(comment) for comment in people)


def test_a_thread_of_only_bot_comments_is_dropped():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    threads = pull_request["reviewThreads"]["nodes"]
    for comment in threads[0]["comments"]["nodes"]:
        comment["author"] = A_BOT

    document = document_of(pull_request)

    assert [thread.path for thread in document.review_threads] == [
        thread["path"] for thread in threads[1:]
    ]


def test_a_recorded_review_summary_follows_the_comment_before_it():
    pull_request = OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY
    review = pull_request["reviews"]["nodes"][REVIEW_WITH_A_BODY]
    comments = pull_request["comments"]["nodes"]

    document = document_of(pull_request)

    assert document.comments == (
        *(comment_of(comment) for comment in comments),
        comment_of(review, ReviewVerdict.COMMENTED),
    )


def test_a_review_summary_sits_among_the_comments_by_time():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    before, after = pull_request["comments"]["nodes"][3:5]
    review = pull_request["reviews"]["nodes"][REVIEW_WITH_A_BODY]
    # Moved between two comments, and given another verdict.
    review["createdAt"] = "2024-10-07T20:16:50Z"
    review["state"] = "CHANGES_REQUESTED"
    assert before["createdAt"] < review["createdAt"] < after["createdAt"]

    document = document_of(pull_request)

    assert document.comments[3:6] == (
        comment_of(before),
        comment_of(review, ReviewVerdict.CHANGES_REQUESTED),
        comment_of(after),
    )


def test_an_approval_is_approved():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    pull_request["reviews"]["nodes"][REVIEW_WITH_A_BODY]["state"] = "APPROVED"

    assert document_of(pull_request).comments[-1].verdict is ReviewVerdict.APPROVED


def review_verdicts(pull_request):
    return [comment.verdict for comment in document_of(pull_request).comments if comment.verdict]


def test_a_review_with_an_empty_body_is_skipped():
    reviews = OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY["reviews"]["nodes"]
    assert sum(1 for review in reviews if review["body"] == "") == len(reviews) - 1

    assert review_verdicts(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY) == [ReviewVerdict.COMMENTED]


def test_a_review_whose_body_is_only_whitespace_is_skipped():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    pull_request["reviews"]["nodes"][REVIEW_WITH_A_BODY]["body"] = " \r\n"

    assert review_verdicts(pull_request) == []


def test_a_pending_review_is_skipped():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    pull_request["reviews"]["nodes"][REVIEW_WITH_A_BODY]["state"] = "PENDING"

    assert review_verdicts(pull_request) == []


def test_a_dismissed_review_is_commented():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    pull_request["reviews"]["nodes"][REVIEW_WITH_A_BODY]["state"] = "DISMISSED"

    assert review_verdicts(pull_request) == [ReviewVerdict.COMMENTED]


def test_a_bots_review_is_skipped():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    pull_request["reviews"]["nodes"][REVIEW_WITH_A_BODY]["author"] = A_BOT

    assert review_verdicts(pull_request) == []


def test_a_bots_comment_is_skipped():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    first, *rest = pull_request["comments"]["nodes"]
    first["author"] = A_BOT

    document = document_of(pull_request)

    assert [comment.permalink for comment in document.comments[: len(rest)]] == [
        comment["url"] for comment in rest
    ]


def test_a_bots_pull_request_gives_no_document():
    assert BOTS_CLOSED_PULL_REQUEST["author"]["__typename"] == "Bot"

    assert pull_request_document(REPO, BOTS_CLOSED_PULL_REQUEST) is None


def test_a_pending_thread_comment_is_skipped():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    thread = pull_request["reviewThreads"]["nodes"][THREAD_OF_THREE_COMMENTS]
    first, pending, last = thread["comments"]["nodes"]
    pending["state"] = "PENDING"

    document = document_of(pull_request)

    assert document.review_threads[THREAD_OF_THREE_COMMENTS].comments == (
        comment_of(first),
        comment_of(last),
    )


def test_a_thread_of_only_pending_comments_is_dropped():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    threads = pull_request["reviewThreads"]["nodes"]
    for comment in threads[0]["comments"]["nodes"]:
        comment["state"] = "PENDING"

    document = document_of(pull_request)

    assert [thread.path for thread in document.review_threads] == [
        thread["path"] for thread in threads[1:]
    ]


def test_a_review_in_a_state_github_adds_later_is_commented():
    pull_request = edited_copy_of(OPEN_PULL_REQUEST_WITH_A_REVIEW_SUMMARY)
    pull_request["reviews"]["nodes"][REVIEW_WITH_A_BODY]["state"] = "A_STATE_ADDED_LATER"

    assert review_verdicts(pull_request) == [ReviewVerdict.COMMENTED]
