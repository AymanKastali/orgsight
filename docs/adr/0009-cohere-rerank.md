# 0009. Rerank Candidates with Cohere Rerank

Date: 2026-12-07
Status: Accepted

## Context
Fused search returns many Candidates; only the best few should become
Evidence in the answer prompt.

## Decision
Cohere Rerank (latest model at build time) through `cohere`, applied to
fused Candidates.

## Alternatives considered
- **Voyage rerank:** same vendor as embeddings; compared on the Golden set.
- **Self-hosted Qwen3 or BGE reranker:** no API cost, needs a GPU.

## Consequences
One more API key and call per Question. Phase 2 measures the gain over no
reranking.

## Sources
- [Top reranking models to boost RAG accuracy in 2026 (Redis)](https://redis.io/blog/top-reranking-models-rag-accuracy/)
