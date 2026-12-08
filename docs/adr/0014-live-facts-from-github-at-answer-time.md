# 0014. Fetch volatile facts live from GitHub

Date: 2026-12-07
Status: Accepted

## Context
Ticket status, PR state and assignees change hourly. An index answer that
says "open" for a ticket closed yesterday is an anti-goal.

## Decision
Volatile facts are Live facts: fetched from GitHub at answer time by an
agent tool and stamped with their fetch time. The index holds stable
knowledge only.

## Alternatives considered
- **Index everything and rely on Sync:** minutes of lag is still wrong for
  "is it fixed?".

## Consequences
Status questions cost a GitHub call. Answers show "as of" times.
