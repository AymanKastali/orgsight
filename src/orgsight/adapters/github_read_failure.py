"""Translating githubkit's failures into SourceReadFailed, the one failure a Connector raises.

githubkit's exceptions keep the request, whose headers hold the token, so the SourceReadFailed
raised here chains to nothing and its message holds only our own words.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import overload

import pydantic
from githubkit.exception import (
    GitHubException,
    GraphQLError,
    GraphQLFailed,
    GraphQLPaginationError,
    RateLimitExceeded,
    RequestFailed,
    RequestTimeout,
)

from orgsight.ingestion.connector import SourceReadFailed

SECONDS_PER_MINUTE = 60
UNKNOWN_ERROR_CODE = "UNKNOWN"
NETWORK_ERROR = "network error"


@dataclass(frozen=True, slots=True)
class GitHubRefusal:
    """GitHub answered with an error status the caller said it expects."""

    status: int


@overload
def ask_github[T](subject: str, request: Callable[[], T]) -> T: ...


@overload
def ask_github[T](
    subject: str, request: Callable[[], T], *, expected_refusals: frozenset[int]
) -> T | GitHubRefusal: ...


def ask_github[T](
    subject: str,
    request: Callable[[], T],
    *,
    expected_refusals: frozenset[int] = frozenset(),
) -> T | GitHubRefusal:
    """What `request` returns, or a GitHubRefusal for an expected error status. Any other
    failure raises SourceReadFailed whose message starts with `subject`, what was being read.
    A rate limit is never an expected refusal, though GitHub may answer it with a 403."""
    try:
        return request()
    except RateLimitExceeded as error:
        cause = _rate_limit_cause(error.retry_after)
    except RequestFailed as error:
        status = error.response.status_code
        if status in expected_refusals:
            return GitHubRefusal(status)
        cause = f"GitHub answered {status}"
    except RequestTimeout:
        cause = "timed out"
    except GraphQLError as error:
        cause = _graphql_cause(error)
    except GitHubException:
        cause = NETWORK_ERROR
    except pydantic.ValidationError:
        cause = "an answer that could not be read"
    # Raised outside the except blocks so it chains to nothing.
    raise SourceReadFailed(f"{subject}: {cause}")


def _rate_limit_cause(retry_after: timedelta) -> str:
    minutes = math.ceil(retry_after.total_seconds() / SECONDS_PER_MINUTE)
    return f"rate limit reached, resets in about {minutes} minutes"


def _graphql_cause(error: GraphQLError) -> str:
    if isinstance(error, GraphQLFailed):
        return _refused_query_cause(error)
    if isinstance(error, GraphQLPaginationError):
        return "GitHub's answer could not be paged"
    return NETWORK_ERROR


def _refused_query_cause(error: GraphQLFailed) -> str:
    """Only the error codes: GitHub's messages can echo the query's values."""
    codes = [reported.type or UNKNOWN_ERROR_CODE for reported in error.response.errors or []]
    return f"GitHub refused the query ({', '.join(codes)})"
