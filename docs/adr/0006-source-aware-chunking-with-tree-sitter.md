# 0006. Chunk each Source by its own structure

Date: 2026-12-07
Status: Proposed

## Context
Fixed-size chunks cut functions in half and mix unrelated comments, which
hurts what Retrieval can find.

## Decision
Code is split into functions and classes with tree-sitter (one parser stack
for Python, Go, JS/TS, YAML, Dockerfile). Issues and PRs are split by
comment thread. Docs are split by heading with `markdown-it-py`.

## Alternatives considered
- **Fixed-size token windows:** simplest, measurably worse for code.
- **LLM-based semantic chunking:** costly per chunk and not deterministic.

## Consequences
Each Source needs its own chunker. Chunk sizes are tuned on the Golden set.
The same tree-sitter parse feeds Symbols into the knowledge graph.

## Sources
- [Better retrieval beats better models for large codebases](https://sderosiaux.substack.com/p/better-retrieval-beats-better-models)
