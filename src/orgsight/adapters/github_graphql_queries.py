"""The GraphQL texts that read issues and pull requests, each field written once.

A connection is a list GitHub hands out in pages. The query asks for the first page of each
connection of an item; when it says more follow, `Connection.follow_up_query` asks for the rest.
`repository` is the only field at the top of an item query, and a connection the only field
under the inline fragment in `node(id:)`, because githubkit's paginator follows the first
`pageInfo` it finds.
"""

from dataclasses import dataclass

_AUTHOR = "author { __typename login }"
_COMMENT_FIELDS = f"{_AUTHOR} body url createdAt"
_PAGE_INFO = "pageInfo { hasNextPage endCursor }"
FOLLOW_UP_PAGE_SIZE = 100


@dataclass(frozen=True, slots=True)
class Connection:
    """One list of an item that GitHub pages: `owner_type` is the GraphQL type that has it,
    `name` its field, `node_fields` what to read of each node, `first` the first page's size."""

    owner_type: str
    name: str
    node_fields: str
    first: int

    def selection(self) -> str:
        return f"{self.name}(first: {self.first}) {{ nodes {{ {self.node_fields} }} {_PAGE_INFO} }}"

    def follow_up_query(self) -> str:
        """The query for the pages after the first, of the owner whose node id is `$id`."""
        return (
            "query($id: ID!, $cursor: String) { node(id: $id) { "
            f"... on {self.owner_type} {{ "
            f"{self.name}(first: {FOLLOW_UP_PAGE_SIZE}, after: $cursor) "
            f"{{ nodes {{ {self.node_fields} }} {_PAGE_INFO} }} "
            "} } }"
        )


ISSUE_COMMENTS = Connection("Issue", "comments", _COMMENT_FIELDS, first=100)
PULL_REQUEST_COMMENTS = Connection("PullRequest", "comments", _COMMENT_FIELDS, first=50)
REVIEWS = Connection("PullRequest", "reviews", f"{_AUTHOR} body url state createdAt", first=20)
THREAD_COMMENTS = Connection(
    "PullRequestReviewThread", "comments", f"{_COMMENT_FIELDS} diffHunk", first=20
)
REVIEW_THREADS = Connection(
    "PullRequest", "reviewThreads", f"id path {THREAD_COMMENTS.selection()}", first=30
)

_ITEM_FIELDS = f"id number title url body state createdAt updatedAt {_AUTHOR}"
_ISSUES_PER_PAGE = 50
_PULL_REQUESTS_PER_PAGE = 20


def _items_query(items: str, per_page: int, item_fields: str) -> str:
    return (
        "query($owner: String!, $name: String!, $cursor: String) { "
        "repository(owner: $owner, name: $name) { "
        f"{items}(first: {per_page}, after: $cursor, "
        "orderBy: {field: CREATED_AT, direction: ASC}) { "
        f"nodes {{ {item_fields} }} {_PAGE_INFO} "
        "} } }"
    )


ISSUES_QUERY = _items_query(
    "issues", _ISSUES_PER_PAGE, f"{_ITEM_FIELDS} {ISSUE_COMMENTS.selection()}"
)
PULL_REQUESTS_QUERY = _items_query(
    "pullRequests",
    _PULL_REQUESTS_PER_PAGE,
    f"{_ITEM_FIELDS} {PULL_REQUEST_COMMENTS.selection()} {REVIEWS.selection()} "
    f"{REVIEW_THREADS.selection()}",
)
