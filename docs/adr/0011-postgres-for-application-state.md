# 0011. Keep application state in Postgres

Date: 2026-12-07
Status: Accepted

## Context
Sync cursors, users, Feedback, Eval run results and agent conversation
checkpoints are relational and transactional.

## Decision
Postgres, with `psycopg`, SQLAlchemy and Alembic migrations.

## Alternatives considered
- **Storing state in Redis or Qdrant payloads:** no transactions, no schema.

## Consequences
Every schema change goes through an Alembic migration.
