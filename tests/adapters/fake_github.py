"""A GitHub that answers from the test: a real client whose requests never leave the process."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
from githubkit import GitHub

from orgsight.adapters.github_client import github_client

A_TOKEN = "a-placeholder-token"  # not a real token's shape, so gitleaks stays quiet
FIXTURES = Path(__file__).parent.parent / "fixtures" / "github"

type Answer = Callable[[httpx2.Request], httpx2.Response]


def json_answer(status: int, body: object, headers: dict[str, str] | None = None) -> Answer:
    return lambda _request: httpx2.Response(status, json=body, headers=headers)


def refusal(status: int, headers: dict[str, str] | None = None) -> Answer:
    """GitHub's short error body: {"message": ...}."""
    return json_answer(status, {"message": f"refused with {status}"}, headers)


def redirect_to(url: str) -> Answer:
    return lambda _request: httpx2.Response(302, headers={"location": url})


def bytes_answer(content: bytes) -> Answer:
    return lambda _request: httpx2.Response(200, content=content)


def failing_with(error: Exception) -> Answer:
    def fail(_request: httpx2.Request) -> httpx2.Response:
        raise error

    return fail


def in_turn(*answers: Answer) -> Answer:
    """The first request gets the first answer, the second the second; the last repeats."""
    remaining = list(answers)

    def answer(request: httpx2.Request) -> httpx2.Response:
        next_answer = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        return next_answer(request)

    return answer


def recorded(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text())


def assert_holds_no_token_or_url(failure: BaseException) -> None:
    assert failure.__cause__ is None
    assert failure.__context__ is None
    assert A_TOKEN not in str(failure)
    assert "http" not in str(failure)


class FakeGitHub:
    """A real client built by `github_client`, whose requests are answered by URL path."""

    def __init__(self, answers: dict[str, Answer]) -> None:
        self._answers = answers
        self.requests: list[httpx2.Request] = []
        self.client: GitHub = github_client(A_TOKEN, httpx2.MockTransport(self._answer))

    def paths_asked(self) -> list[str]:
        return [request.url.path for request in self.requests]

    def graphql_variables_asked(self) -> list[dict[str, object]]:
        return [json.loads(request.content).get("variables", {}) for request in self.requests]

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        path = request.url.path
        if path not in self._answers:
            raise AssertionError(f"no answer for {path}")
        return self._answers[path](request)
