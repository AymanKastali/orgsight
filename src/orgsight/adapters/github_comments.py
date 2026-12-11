"""Reading GitHub's comment nodes and their authors, shared by issues and pull requests."""

from collections.abc import Iterable, Iterator
from typing import Any

from orgsight.ingestion.source_document import Comment, ReviewVerdict

# What GitHub shows for the author of an account that has been deleted.
_GHOST_LOGIN = "ghost"
_BOT_TYPENAME = "Bot"
_BOT_LOGIN_SUFFIX = "[bot]"


def is_bot(author: dict[str, Any] | None) -> bool:
    if author is None:
        return False
    return author["__typename"] == _BOT_TYPENAME or author["login"].endswith(_BOT_LOGIN_SUFFIX)


def without_bots(nodes: Iterable[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    return (node for node in nodes if not is_bot(node["author"]))


def people_comments(nodes: list[dict[str, Any]]) -> tuple[Comment, ...]:
    """The comments among `nodes` that people wrote, in their order."""
    return tuple(comment_from(node) for node in without_bots(nodes))


def comment_from(node: dict[str, Any], verdict: ReviewVerdict | None = None) -> Comment:
    return Comment(_comment_login(node["author"]), node["body"], node["url"], verdict)


def _comment_login(author: dict[str, Any] | None) -> str:
    if author is None:
        return _GHOST_LOGIN
    return author["login"]
