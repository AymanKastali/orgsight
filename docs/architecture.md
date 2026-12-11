# OrgSight: architecture

Status: approved 2026-12-07

How OrgSight is built, kept current with the code. What it is for lives in
[product.md](product.md); why each choice was made lives in [adr/](adr/);
terms are defined in [CONTEXT.md](../CONTEXT.md). When the architecture
changes, update this file and its diagrams in the same change.

## Overview

**Diagram:** [indexing and question paths](../.archify/architecture-orgsight-pipeline-20261207-154149/orgsight-pipeline.html)

- **Indexing path.** GitHub events reach one Connector per Source, become
  SourceDocuments, pass Redaction, are split into Chunks per Source and get a
  Context header from Claude Haiku. Chunks land as vectors in Qdrant;
  Entities and Links land in the Neo4j knowledge graph. Indexing jobs flow
  through Redis Streams.
- **Question path.** An Asker asks through MCP, the API or the web UI. The
  agent picks a Route, runs Retrieval (hybrid search in Qdrant plus graph
  traversal in Neo4j), Reranks Candidates into Evidence, fetches Live facts
  from GitHub, and returns a typed Answer with Citations.

## Knowledge graph

**Diagram:** [knowledge graph](../.archify/class-orgsight-knowledge-graph-20261207-150652/orgsight-knowledge-graph.html)

Vectors find similar text; the graph connects the why, the what and the who.
Entities: ProjectItem, Issue, Discussion, PullRequest, Commit, Person, Repo,
File, Symbol, Service, Endpoint. Key chains:

- *Why does X exist?* Symbol → File → Commit → PullRequest → Issue → Discussion
- *Who knows X?* Symbol → File → Commit / PullRequest authors and reviewers,
  weighted by recency
- *How does a flow work?* Symbol → calls Endpoint → exposed by Service → next Symbol

Deterministic Links come first: "fixes #123" and cross-references, GitHub's
linked-issue and timeline APIs, Projects item links, `git blame` and diffs
mapped to Symbols, tree-sitter calls and imports, route ↔ HTTP client
matching across services. Inferred Links from an LLM only fill gaps, such as
an issue naming "the refund flow" in prose ([ADR 0010](adr/0010-neo4j-knowledge-graph-deterministic-links-first.md)).

## Code layout

One package per bounded context, matching the sections of CONTEXT.md, with
adapters outside the domain ([writing-clean-code](../.claude/skills/writing-clean-code/SKILL.md)):

| Package | Owns |
| --- | --- |
| `ingestion` | Source, Connector port, SourceDocument, Sync, Redaction, Chunk |
| `knowledge_graph` | Entity, Link, Symbol, Endpoint |
| `answering` | Question, Asker, Route, Retrieval, Candidate, Evidence, Answer, Citation, Feedback |
| `evaluation` | Golden set, Eval run, Baseline |
| `adapters` | One module per SDK, each implementing a domain port |
| `interfaces` | CLI, FastAPI, MCP server, Streamlit UI |

An import-linter contract keeps domain packages free of adapters and SDKs.

## Cross-cutting rules

- **Permissions.** Each Chunk stores its access scope; Retrieval filters by
  the Asker's GitHub permissions ([ADR 0015](adr/0015-permission-aware-retrieval.md)).
- **Redaction** runs before anything is embedded, sent to an LLM or stored
  ([ADR 0005](adr/0005-redaction-with-gitleaks-and-presidio.md)).
- **Ingested text is data.** It enters prompts inside delimited data blocks;
  the system prompt tells the model to ignore instructions there. All tools
  are read-only.
- **Freshness.** Volatile facts are Live facts with a fetch time
  ([ADR 0014](adr/0014-live-facts-from-github-at-answer-time.md)); indexed items
  are pinned to a commit SHA or `updated_at`.
- **Observability.** Every Retrieval, tool and model call is traced with
  latency, tokens and cost ([ADR 0018](adr/0018-opentelemetry-and-langfuse.md)).

## Stack

Each choice links to its ADR. Versions are the latest stable releases that
lock together on 2026-12-07; the scaffold step moves them into
`pyproject.toml`, `uv.lock` and `compose.yaml`, which then become the source
of truth and this column is deleted.

| Concern | Choice | Version | ADR |
| --- | --- | --- | --- |
| Language and tooling | Python, uv, ruff, ty, pytest | 3.14.10, 0.13.13, 0.17.6, 1.2.0, 9.2.0 | [0001](adr/0001-python-3-14-with-uv.md) |
| GitHub access | GitHub App, `githubkit` over `httpx2` | 0.17.1, 2.18.1 | [0002](adr/0002-github-app-for-github-access.md) |
| Sync | Webhooks + reconciliation | — | [0003](adr/0003-webhook-sync-with-reconciliation.md) |
| Indexing jobs | Redis Streams, `redis` | Redis 8.12.1, redis-py 8.2.0 | [0004](adr/0004-redis-streams-for-indexing-jobs.md) |
| Redaction | gitleaks, Presidio | 8.30.1, 2.2.366 | [0005](adr/0005-redaction-with-gitleaks-and-presidio.md) |
| Chunking | `tree-sitter` with the official grammar wheels `tree-sitter-python`, `tree-sitter-go`, `tree-sitter-javascript`, `tree-sitter-typescript`; `markdown-it-py` | 0.27.0; 0.25.0, 0.25.0, 0.25.0, 0.23.2; 4.3.0 | [0006](adr/0006-source-aware-chunking-with-tree-sitter.md) |
| Embeddings | Ollama serving `qwen3-embedding:4b`, `ollama` client | 0.40.21, 0.6.5 | [0021](adr/0021-local-embeddings-with-qwen3-and-ollama.md) |
| Vector and sparse search | Qdrant, `qdrant-client` | 1.20.3, 1.20.0 | [0008](adr/0008-qdrant-for-hybrid-search.md) |
| Rerank | Cohere Rerank, `cohere` | 7.3.2 | [0009](adr/0009-cohere-rerank.md) |
| Knowledge graph | Neo4j Community, `neo4j`, `neo4j-graphrag` | 2026.10.2, 6.4.1, 1.24.0 | [0010](adr/0010-neo4j-knowledge-graph-deterministic-links-first.md) |
| Application state | Postgres, `psycopg`, SQLAlchemy, Alembic | 19.0, 3.3.9, 2.1.10, 1.20.1 | [0011](adr/0011-postgres-for-application-state.md) |
| Models | `anthropic`: Claude Haiku, Sonnet, Opus 5.5 | 2.17.0 | [0012](adr/0012-claude-model-tiers.md) |
| Agent | LangGraph, `langchain-anthropic`, `langgraph-checkpoint-postgres`, Pydantic | 1.2.25, 1.9.0, 3.2.1, 2.14.4 | [0013](adr/0013-langgraph-for-the-agent.md) |
| Interfaces | `mcp`, FastAPI + Uvicorn (SSE), Streamlit | 2.3.0, 0.165.2 + 0.55.0, 1.68.0 | [0016](adr/0016-interfaces-mcp-api-streamlit.md) |
| Evaluation | Ragas, DeepEval | 0.4.4, 4.3.7 | [0017](adr/0017-ragas-and-deepeval-for-evals.md) |
| Observability | OpenTelemetry SDK, Langfuse (self-hosted) | 1.46.1, server 4.94.0, SDK 5.3.0 | [0018](adr/0018-opentelemetry-and-langfuse.md) |
| Semantic cache | RedisVL | 0.34.0 | [0019](adr/0019-semantic-cache-with-redisvl.md) |
| Deploy | Docker Engine + Compose, Hetzner, Terraform + `hcloud`, Caddy, GitHub Actions + GHCR, untracked `.env` | 29.10.1 + 5.8.1, 1.17.3 + 1.71.0, 2.11.9 | [0020](adr/0020-docker-compose-on-hetzner.md), [0022](adr/0022-secrets-in-an-untracked-env-file.md) |

## Technical risks

- **GitHub rate limits.** A full Sync of ~5,000 issues and PRs with comments
  and timelines needs the GitHub App token, GraphQL batching and backoff.
- **Cross-service Links are heuristic.** Per-framework extractors (FastAPI,
  Django, Gin, Express) start with what the builder's repos actually use.
- **Embedding choice is unverified on the builder's repos.** Phase 2 compares options
  on the Golden set.
- **Cost.** Context headers are one Haiku call per Chunk on first index;
  phase 1 measures corpus size before enabling them.

## Tuned on the Golden set, not decided up front

Chunk sizes, top-k, fusion weights, recency decay, prompt wording, agent step
budget, cache TTLs, Routes beyond the six in product.md, per-framework
extractors beyond the first ones, UI details. Each change reports its Eval
run delta.
