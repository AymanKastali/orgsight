# 0010. Keep a Neo4j knowledge graph, deterministic Links first

Date: 2026-12-07
Status: Proposed

## Context
Most developer questions follow links: Symbol → Commit → PR → Issue for
"why", authorship for "who knows". Vector search alone finds similar text,
not these chains. LLM-extracted graphs are less reliable than ones derived
from code structure.

## Decision
Neo4j Community with the `neo4j` driver and `neo4j-graphrag`. Links come
from structure first (GitHub APIs, git, tree-sitter, route ↔ client
matching); LLM-inferred Links only fill gaps and are marked as inferred.

## Alternatives considered
- **Postgres recursive CTEs:** no new service, but multi-hop queries become
  long and hard to read.

## Consequences
Graph traversal is an agent tool. Inferred Links can be filtered out when
precision matters.

## Sources
- [Reliable Graph-RAG for Codebases (arXiv 2601.08773)](https://arxiv.org/html/2601.08773)
- [Comparative analysis of graph databases for GraphRAG (DEV)](https://dev.to/yigit-konur/a-comparative-analysis-of-graph-databases-for-ai-agent-workflows-and-graphrag-architectures-1lia)
