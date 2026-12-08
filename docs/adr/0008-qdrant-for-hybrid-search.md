# 0008. Use Qdrant for hybrid vector and keyword search

Date: 2026-12-07
Status: Accepted

## Context
Retrieval needs dense (meaning) and sparse (BM25 keyword) search fused
together, filtered by Source, repo, state, date and access scope, in one query.

## Decision
Qdrant: dense and sparse vectors per Chunk, RRF fusion and payload filters
in a single query.

## Alternatives considered
- **Postgres + pgvector + ParadeDB:** one fewer service, but hybrid fusion
  and filtering are assembled by hand.

## Consequences
One more service in Compose. Access scope lives in each Chunk's payload.

## Sources
- [Vector Database Comparison 2026 (BigData Boutique)](https://bigdataboutique.com/blog/vector-database-comparison)
- [Hybrid search and reranking for RAG (WZ-IT)](https://wz-it.com/en/knowledge/ki/hybrid-search-reranking/)
