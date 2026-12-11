"""Building the GitHub client: the one place its timeout, retries and logging are decided."""

import logging
from datetime import timedelta

import httpx2
from githubkit import GitHub
from githubkit.exception import GitHubException, RateLimitExceeded
from githubkit.retry import RETRY_SERVER_ERROR, RetryOption

REQUEST_TIMEOUT_SECONDS = 30.0
# A rate limit that resets later than this fails the read instead of stalling it.
LONGEST_RATE_LIMIT_WAIT = timedelta(minutes=1)
FIRST_ATTEMPT = 0
DO_NOT_RETRY = RetryOption(do_retry=False)


def github_client(token: str, transport: httpx2.BaseTransport | None = None) -> GitHub:
    """A client that reads with `token`. `transport` is how requests are sent: the network by
    default, a fake in tests. Keep the client while its answers are used: githubkit closes a
    client that has been collected. Building it also quiets the githubkit and httpx2 loggers
    for the whole process, so no request URL reaches a log."""
    _keep_urls_out_of_logs()
    return GitHub(
        token,
        timeout=REQUEST_TIMEOUT_SECONDS,
        auto_retry=_should_retry,
        http_cache=False,
        transport=transport,
    )


def _should_retry(error: GitHubException, retry_count: int) -> RetryOption:
    """A rate limit is waited out once, when it resets soon; a server error is retried as
    githubkit does by default."""
    if isinstance(error, RateLimitExceeded):
        return _rate_limit_retry(error, retry_count)
    return RETRY_SERVER_ERROR(error, retry_count)


def _rate_limit_retry(error: RateLimitExceeded, retry_count: int) -> RetryOption:
    if retry_count == FIRST_ATTEMPT and error.retry_after <= LONGEST_RATE_LIMIT_WAIT:
        return RetryOption(do_retry=True, retry_after=error.retry_after)
    return DO_NOT_RETRY


def _keep_urls_out_of_logs() -> None:
    """The archive URL GitHub redirects to carries a short-lived credential of its own.
    githubkit logs request URLs when it retries, and httpx2, which it sends requests with, at
    the info level on every request."""
    logging.getLogger("githubkit").setLevel(logging.ERROR)
    logging.getLogger("httpx2").setLevel(logging.WARNING)
