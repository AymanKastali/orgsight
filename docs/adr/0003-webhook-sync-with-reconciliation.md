# 0003. Sync by webhook, repaired by scheduled reconciliation

Date: 2026-12-07
Status: Accepted

## Context
Answers must reflect changes within minutes, and webhooks can be missed
(downtime, delivery failures).

## Decision
A webhook Sync handles each event as it arrives. A scheduled reconciliation
Sync walks each Source from its Sync cursor and repairs anything missed.
Every indexed item is pinned to a commit SHA or `updated_at`, so re-indexing
the same version does nothing.

## Alternatives considered
- **Periodic full re-index only:** hours of staleness and wasted embedding cost.
- **Webhooks only:** a missed event leaves the index wrong with no repair.

## Consequences
Sync cursors are stored in Postgres. Indexing jobs must be idempotent.
