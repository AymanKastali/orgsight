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
from githubkit.exception import GitHubException, RateLimitExceeded, RequestFailed, RequestTimeout

from orgsight.ingestion.connector import SourceReadFailed

SECONDS_PER_MINUTE = 60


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
    except GitHubException:
        cause = "network error"
    except pydantic.ValidationError:
        cause = "an answer that could not be read"
    # Raised outside the except blocks so it chains to nothing.
    raise SourceReadFailed(f"{subject}: {cause}")


def _rate_limit_cause(retry_after: timedelta) -> str:
    minutes = math.ceil(retry_after.total_seconds() / SECONDS_PER_MINUTE)
    return f"rate limit reached, resets in about {minutes} minutes"
