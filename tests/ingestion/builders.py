"""Builders for ingestion test data, shared by the test modules that need a SourceDocument."""

from dataclasses import replace
from datetime import UTC, datetime

from orgsight.ingestion.source_document import (
    Comment,
    DocumentMetadata,
    DocumentState,
    Repo,
    ReviewThread,
    Source,
    SourceDocument,
    SourceDocumentRef,
)

REPO = Repo("pallets", "markupsafe")
CREATED_AT = datetime(2026, 1, 5, tzinfo=UTC)


def an_issue_metadata(number: int = 1, title: str = "An issue") -> DocumentMetadata:
    return DocumentMetadata(
        ref=SourceDocumentRef(REPO, number=number),
        source=Source.ISSUE,
        title=title,
        permalink=f"https://github.com/{REPO}/issues/{number}",
        author_login="octocat",
        created_at=CREATED_AT,
        updated_at=CREATED_AT,
        version=CREATED_AT.isoformat(),
        state=DocumentState.OPEN,
    )


def a_code_metadata(path: str = "src/markupsafe/__init__.py") -> DocumentMetadata:
    sha = "0123abc"
    return DocumentMetadata(
        ref=SourceDocumentRef(REPO, path=path),
        source=Source.CODE,
        title=path,
        permalink=f"https://github.com/{REPO}/blob/{sha}/{path}",
        author_login=None,
        created_at=None,
        updated_at=None,
        version=sha,
        state=DocumentState.CURRENT,
    )


def a_code_document(body: str = "x = 1\n") -> SourceDocument:
    return SourceDocument(a_code_metadata(), body)


def an_issue_document(
    body: str = "Body",
    comments: tuple[Comment, ...] = (),
    title: str = "An issue",
) -> SourceDocument:
    return SourceDocument(an_issue_metadata(title=title), body, comments)


def a_pull_request_document(
    body: str = "Body",
    comments: tuple[Comment, ...] = (),
    review_threads: tuple[ReviewThread, ...] = (),
) -> SourceDocument:
    metadata = replace(
        an_issue_metadata(),
        source=Source.PULL_REQUEST,
        permalink=f"https://github.com/{REPO}/pull/1",
    )
    return SourceDocument(metadata, body, comments, review_threads)


def a_comment(text: str, author_login: str = "octocat", comment_id: int = 1) -> Comment:
    return Comment(
        author_login, text, f"https://github.com/{REPO}/issues/1#issuecomment-{comment_id}"
    )


def a_review_thread(diff_hunk: str, *comment_texts: str) -> ReviewThread:
    comments = tuple(
        a_comment(text, comment_id=comment_id)
        for comment_id, text in enumerate(comment_texts, start=1)
    )
    return ReviewThread("src/app.py", diff_hunk, comments)


def numbered_lines(count: int) -> str:
    """`line 1` to `line <count>`, each on its own line."""
    return "".join(f"line {number}\n" for number in range(1, count + 1))
