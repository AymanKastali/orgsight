import pytest

from orgsight.adapters.github_graphql_queries import ISSUE_COMMENTS, REVIEWS, ItemsQuery
from orgsight.adapters.github_graphql_reader import GraphQLReader
from orgsight.ingestion.connector import SourceReadFailed
from tests.adapters.fake_github import FakeGitHub, in_turn, json_answer, refusal
from tests.ingestion.builders import REPO

QUERY = "query($cursor: String) { repository { issues { nodes { id } } } }"
SUBJECT = "issues of o/n"


def page_of(nodes, end_cursor, *, has_next_page):
    page_info = {"hasNextPage": has_next_page, "endCursor": end_cursor}
    return {"data": {"repository": {"issues": {"nodes": nodes, "pageInfo": page_info}}}}


def reader_of(github):
    return GraphQLReader(github.client, SUBJECT)


def test_pages_reads_until_github_says_there_is_no_next_page():
    first, second = (
        page_of(["a"], "c1", has_next_page=True),
        page_of(["b"], "c2", has_next_page=False),
    )
    github = FakeGitHub({"/graphql": in_turn(json_answer(200, first), json_answer(200, second))})

    assert list(reader_of(github).pages(QUERY, {})) == [first["data"], second["data"]]
    assert github.graphql_variables_asked()[1]["cursor"] == "c1"


@pytest.mark.usefixtures("waits")
def test_a_failure_on_a_later_page_raises_after_the_earlier_page_was_yielded():
    first = page_of(["a"], "c1", has_next_page=True)
    github = FakeGitHub({"/graphql": in_turn(json_answer(200, first), refusal(502))})
    received = []

    with pytest.raises(SourceReadFailed, match=SUBJECT):
        for data in reader_of(github).pages(QUERY, {}):
            received.append(data)

    assert received == [first["data"]]


def test_a_whole_connection_without_a_next_page_asks_nothing():
    comments = {"nodes": ["a"], "pageInfo": {"hasNextPage": False}}
    owner = {"id": "I_1", "comments": comments}
    github = FakeGitHub({})

    assert reader_of(github).whole_connection(owner, ISSUE_COMMENTS) == comments
    assert github.requests == []


def test_a_whole_connection_reads_the_rest_by_the_owners_id_from_its_end_cursor():
    owner = {
        "id": "I_1",
        "comments": {"nodes": ["a"], "pageInfo": {"hasNextPage": True, "endCursor": "c1"}},
    }
    rest = {
        "data": {
            "node": {
                "comments": {
                    "nodes": ["b"],
                    "pageInfo": {"hasNextPage": False, "endCursor": "c2"},
                }
            }
        }
    }
    github = FakeGitHub({"/graphql": json_answer(200, rest)})

    assert reader_of(github).whole_connection(owner, ISSUE_COMMENTS)["nodes"] == ["a", "b"]
    assert github.graphql_variables_asked() == [{"id": "I_1", "cursor": "c1"}]


def test_whole_connection_keeps_the_connections_page_info_and_holds_every_node():
    page_info = {"hasNextPage": True, "endCursor": "c1"}
    owner = {"id": "I_1", "comments": {"nodes": ["a"], "pageInfo": page_info}}
    rest = {
        "data": {
            "node": {
                "comments": {
                    "nodes": ["b"],
                    "pageInfo": {"hasNextPage": False, "endCursor": "c2"},
                }
            }
        }
    }
    github = FakeGitHub({"/graphql": json_answer(200, rest)})

    assert reader_of(github).whole_connection(owner, ISSUE_COMMENTS) == {
        "nodes": ["a", "b"],
        "pageInfo": page_info,
    }


def test_repo_items_yields_the_items_of_every_page_asked_of_the_repo():
    first, second = (
        page_of(["a"], "c1", has_next_page=True),
        page_of(["b"], "c2", has_next_page=False),
    )
    github = FakeGitHub({"/graphql": in_turn(json_answer(200, first), json_answer(200, second))})

    items = list(reader_of(github).repo_items(REPO, ItemsQuery("issues", QUERY)))

    assert items == ["a", "b"]
    assert github.graphql_variables_asked()[0] == {"owner": "pallets", "name": "markupsafe"}


def test_with_whole_connections_completes_each_connection_named():
    comments = {"nodes": ["a"], "pageInfo": {"hasNextPage": False}}
    first_reviews = {"nodes": ["r1"], "pageInfo": {"hasNextPage": True, "endCursor": "c1"}}
    owner = {"id": "PR_1", "number": 7, "comments": comments, "reviews": first_reviews}
    rest = {
        "data": {
            "node": {
                "reviews": {"nodes": ["r2"], "pageInfo": {"hasNextPage": False, "endCursor": "c2"}}
            }
        }
    }
    github = FakeGitHub({"/graphql": json_answer(200, rest)})

    completed = reader_of(github).with_whole_connections(owner, ISSUE_COMMENTS, REVIEWS)

    assert completed == owner | {
        "reviews": {"nodes": ["r1", "r2"], "pageInfo": first_reviews["pageInfo"]}
    }
