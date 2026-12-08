# 0001. Use Python 3.14 with uv, ruff, ty and pytest

Date: 2026-12-07
Status: Accepted

## Context
The AI ecosystem (model SDKs, eval and agent frameworks) is Python-first, and
most kptac repos already use Python. The builder asked for the newest
Python that every dependency supports.

## Decision
Python 3.14. uv manages the interpreter, dependencies and lockfile; ruff
formats and lints; ty type-checks; pytest runs tests.

## Alternatives considered
- **Python 3.15:** Presidio and `voyageai` require Python < 3.15.
- **Poetry, mypy, black:** slower and split across three tools where uv and
  ruff cover the same ground.

## Consequences
Every command runs through `uv run`. Moving to 3.15 waits on Presidio and
`voyageai`.
