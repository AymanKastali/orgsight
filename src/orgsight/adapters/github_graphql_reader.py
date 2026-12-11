"""Reading GitHub's GraphQL pages, failing only as SourceReadFailed."""

from collections.abc import Iterator
from typing import Any

from githubkit import GitHub

from orgsight.adapters.github_graphql_queries import Connection
from orgsight.adapters.github_read_failure import ask_github


class GraphQLReader:
    """Reads GraphQL pages for one subject, such as `issues of owner/name`, the words every
    failure starts with."""

    def __init__(self, client: GitHub, subject: str) -> None:
        self._client = client
        self._subject = subject

    def pages(self, query: str, variables: dict[str, object]) -> Iterator[dict[str, Any]]:
        """The `data` of each page of `query`, fetched as it is asked for."""
        paginator = self._client.graphql.paginate(query, variables=variables)
        while (data := ask_github(self._subject, lambda: next(paginator, None))) is not None:
            yield data

    def whole_connection(self, owner: dict[str, Any], connection: Connection) -> dict[str, Any]:
        """The owner's `connection` as GraphQL gave it, its `nodes` holding every node."""
        return owner[connection.name] | {"nodes": self.all_nodes(owner, connection)}

    def all_nodes(self, owner: dict[str, Any], connection: Connection) -> list[dict[str, Any]]:
        """Every node of the owner's `connection`: those of its first page, then the rest."""
        first_page = owner[connection.name]
        nodes = list(first_page["nodes"])
        if first_page["pageInfo"]["hasNextPage"]:
            nodes.extend(self._nodes_after(owner["id"], connection, first_page))
        return nodes

    def _nodes_after(
        self, owner_id: str, connection: Connection, page: dict[str, Any]
    ) -> Iterator[dict[str, Any]]:
        variables = {"id": owner_id, "cursor": page["pageInfo"]["endCursor"]}
        for data in self.pages(connection.follow_up_query(), variables):
            yield from data["node"][connection.name]["nodes"]
