# 0007. Embed with Voyage: a code model and a text model

Date: 2026-12-07
Status: Superseded by [0021](0021-local-embeddings-with-qwen3-and-ollama.md)

## Context
Code and prose embed best with different models. Vendor benchmarks are
self-reported.

## Decision
`voyage-code-4` for code Chunks and a Voyage general text model for issues,
PRs and docs, called through `voyageai`.

## Alternatives considered
- **Qwen3-Embedding (open weights, self-hosted):** no API cost, but a GPU to
  run; compared on the Golden set in phase 2.

## Consequences
Two vector spaces, so code and prose are searched separately and fused.
Phase 2 confirms or replaces this choice with measured results.

## Sources
- [voyage-code-4 announcement](https://blog.voyageai.com/2026/08/13/voyage-code-4/)
- [Best Embedding Models in 2026 (OpenRouter)](https://openrouter.ai/blog/insights/best-embedding-models-2026/)
