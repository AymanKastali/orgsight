# 0004. Queue indexing jobs on Redis Streams

Date: 2026-12-07
Status: Proposed

## Context
Webhooks and reconciliation produce indexing jobs that workers process in
the background. Redis is already in the stack for the semantic cache. The
builder chose Redis Streams.

## Decision
One stream per job type, consumer groups for workers, `XAUTOCLAIM` to take
over jobs from crashed workers, and a dead-letter stream after repeated
failures. Redis runs with AOF persistence. Jobs are keyed by Source + item
+ version, so running one twice is harmless.

## Alternatives considered
- **Procrastinate (Postgres-backed):** fine, but adds a second queueing
  mechanism next to Redis.
- **Celery, RabbitMQ, Kafka:** more moving parts than the load needs.

## Consequences
Retry and dead-letter handling is our code, kept in one adapter. Lost jobs
are repaired by reconciliation ([0003](0003-webhook-sync-with-reconciliation.md)).
