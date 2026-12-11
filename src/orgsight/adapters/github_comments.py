"""Reading GitHub's comment nodes and their authors, shared by issues and pull requests."""

from typing import Any

from orgsight.ingestion.source_document import Comment, ReviewVerdict

# What GitHub shows for the author of an account that has been deleted.
GHOST_LOGIN = "ghost"
_BOT_TYPENAME = "Bot"
_BOT_LOGIN_SUFFIX = "[bot]"


def is_bot(author: dict[str, Any] | None) -> bool:
    if author is None:
        return False
    return author["__typename"] == _BOT_TYPENAME or author["login"].endswith(_BOT_LOGIN_SUFFIX)


def by_people(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The nodes whose author is not a bot."""
    return [node for node in nodes if not is_bot(node["author"])]


def comment_login(author: dict[str, Any] | None) -> str:
    if author is None:
        return GHOST_LOGIN
    return author["login"]


def comment_from(node: dict[str, Any], verdict: ReviewVerdict | None = None) -> Comment:
    return Comment(comment_login(node["author"]), node["body"], node["url"], verdict)
