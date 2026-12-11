"""The GraphQL texts that read issues and pull requests, each field written once.

A connection is a list GitHub hands out in pages. The query asks for the first page of each
connection of an item; when it says more follow, `Connection.rest_query` asks for the rest.
`repository` is the only field at the top of an item query, and a connection the only field
under `node(id:)`, because githubkit's paginator follows the first `pageInfo` it finds.
"""

from dataclasses import dataclass

AUTHOR = "author { __typename login }"
COMMENT_FIELDS = f"{AUTHOR} body url createdAt"
PAGE_INFO = "pageInfo { hasNextPage endCursor }"
REST_PAGE_SIZE = 100


@dataclass(frozen=True, slots=True)
class Connection:
    """One list of an item that GitHub pages: `owner_type` is the GraphQL type that has it,
    `name` its field, `node_fields` what to read of each node, `first` the first page's size."""

    owner_type: str
    name: str
    node_fields: str
    first: int

    def selection(self) -> str:
        return f"{self.name}(first: {self.first}) {{ nodes {{ {self.node_fields} }} {PAGE_INFO} }}"

    def rest_query(self) -> str:
        """The query for the pages after the first, of the owner whose node id is `$id`."""
        return (
            "query($id: ID!, $cursor: String) { node(id: $id) { "
            f"... on {self.owner_type} {{ "
            f"{self.name}(first: {REST_PAGE_SIZE}, after: $cursor) "
            f"{{ nodes {{ {self.node_fields} }} {PAGE_INFO} }} "
            "} } }"
        )


ISSUE_COMMENTS = Connection("Issue", "comments", COMMENT_FIELDS, first=100)
PULL_REQUEST_COMMENTS = Connection("PullRequest", "comments", COMMENT_FIELDS, first=50)
REVIEWS = Connection("PullRequest", "reviews", f"{AUTHOR} body url state createdAt", first=20)
THREAD_COMMENTS = Connection(
    "PullRequestReviewThread", "comments", f"{COMMENT_FIELDS} diffHunk", first=20
)
REVIEW_THREADS = Connection(
    "PullRequest", "reviewThreads", f"id path {THREAD_COMMENTS.selection()}", first=30
)

ITEM_FIELDS = f"id number title url body state createdAt updatedAt {AUTHOR}"
ISSUES_PER_PAGE = 50
PULL_REQUESTS_PER_PAGE = 20


def _items_query(items: str, per_page: int, item_fields: str) -> str:
    return (
        "query($owner: String!, $name: String!, $cursor: String) { "
        "repository(owner: $owner, name: $name) { "
        f"{items}(first: {per_page}, after: $cursor, "
        "orderBy: {field: CREATED_AT, direction: ASC}) { "
        f"nodes {{ {item_fields} }} {PAGE_INFO} "
        "} } }"
    )


ISSUES_QUERY = _items_query(
    "issues", ISSUES_PER_PAGE, f"{ITEM_FIELDS} {ISSUE_COMMENTS.selection()}"
)
PULL_REQUESTS_QUERY = _items_query(
    "pullRequests",
    PULL_REQUESTS_PER_PAGE,
    f"{ITEM_FIELDS} {PULL_REQUEST_COMMENTS.selection()} {REVIEWS.selection()} "
    f"{REVIEW_THREADS.selection()}",
)
