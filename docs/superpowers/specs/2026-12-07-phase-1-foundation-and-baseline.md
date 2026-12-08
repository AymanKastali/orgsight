# Phase 1: foundation and Baseline

Status: approved 2026-12-07

Phase 1 of the [roadmap](../../roadmap.md). It builds the simplest pipeline
that answers a Question with Citations, then measures it. The measurement,
the **Baseline**, is the deliverable that matters most: every later phase
reports its gains against it. Terms are defined in [CONTEXT.md](../../../CONTEXT.md);
choices already justified in an ADR are linked, not repeated.

## Outcome

At the end of phase 1 the builder can run, on their machine:

```text
orgsight index              # read kptac code, issues and PRs into Qdrant
orgsight ask "How does an order get paid end to end?"
orgsight eval --baseline    # score the pipeline on the Golden set
```

`ask` prints an Answer whose claims cite permalinks. `eval` prints
retrieval and answer metrics per Route and stores the run as the Baseline.

## Scope

In:

- Scaffold: `pyproject.toml`, ruff, ty, pytest and import-linter configured
  as the [writing-clean-code](../../../.claude/skills/writing-clean-code/SKILL.md)
  skill requires; `compose.yaml` with Qdrant and Ollama; GitHub Actions running the
  four checks; secrets in an untracked `.env`.
- Three Connectors: code, issues, pull requests (with reviews).
- Redaction, source-aware chunking, dense embeddings, a vector index.
- Naive retrieve-then-answer with Citations.
- A Golden set of 50+ questions and the Eval run that scores it.
- A CLI: `index`, `ask`, `eval`.

Out, and in which phase it arrives:

| Not in phase 1 | Phase |
| --- | --- |
| Comparing embedding models (hosted ones included), sparse/BM25 search and rank fusion, Rerank, Context headers, Summaries, metadata filters, Ragas and the CI eval gate | 2 |
| Commits, Projects, discussions and wiki Connectors; Neo4j; Routes; the agent; Live facts | 3 |
| MCP server, HTTP API, Streamlit UI, conversation memory | 4 |
| GitHub App, webhooks, Redis Streams, Postgres, permission filtering, Langfuse, deploy | 5 |

## Before the first kptac index

Everything up to and including the CLI is built and tested on a public
GitHub repo first. Indexing kptac then needs a read-only fine-grained token
(contents, issues, pull requests) owned by the kptac org, which an org
admin may have to approve. A coverage check lists the repos the token can
and cannot read before the first `index`; unreadable repos are either
granted or left out of the Golden set's expected Evidence.

## How it works

### Indexing

`orgsight index` runs synchronously in one process (no Redis Streams yet).
For each repo the token can read, or each `--repo` given:

1. **Read.** Each Connector emits SourceDocuments.
   - *Code:* the default branch at its current commit SHA, downloaded as one
     archive per repo to spare the rate limit. Indexed file types: Python,
     Go, JS/TS, Markdown, YAML, Dockerfile. Vendored, generated, lock,
     binary and very large files are skipped.
   - *Issues:* title, body and comments, read through GraphQL in batches.
   - *Pull requests:* title, description, general comments and review
     threads (each with its diff hunk). The diff itself is not indexed: the
     code Connector already holds the code.
   - Comments by bots (CI, dependency updaters) are skipped.
   - Each SourceDocument carries its repo, author login, timestamps,
     version (commit SHA for code, `updated_at` otherwise), state (open,
     closed, merged) as of indexing, and its permalink.
2. **Redact** ([ADR 0005](../../adr/0005-redaction-with-gitleaks-and-presidio.md)).
   gitleaks finds secrets; Presidio, with its English models (kptac
   writes tickets in English), finds emails, phone numbers, card
   numbers, IBANs, IP addresses and person names in issue and PR prose.
   Each finding becomes `[REDACTED:<kind>]`. Author logins are GitHub
   metadata and stay. `index` prints a count per kind so false positives
   are visible.
3. **Chunk** ([ADR 0006](../../adr/0006-source-aware-chunking-with-tree-sitter.md)).
   Code: one Chunk per top-level function or class, with the module's
   leftover lines as one more Chunk. Markdown: one Chunk per heading
   section. Issues and PRs: the body as one Chunk, then each review thread,
   then the general comments grouped in order up to a size limit. Every
   Chunk starts with its document's title or path so it reads on its own.
4. **Embed** ([ADR 0021](../../adr/0021-local-embeddings-with-qwen3-and-ollama.md)).
   Every Chunk, code and prose alike, with `qwen3-embedding:4b` running
   locally in Ollama, into one Qdrant collection. No kptac text leaves the
   machine at this step.
5. **Store** ([ADR 0008](../../adr/0008-qdrant-for-hybrid-search.md), dense
   vectors only). The point id derives from the SourceDocument and the
   Chunk's position, so re-indexing overwrites instead of duplicating. A
   SourceDocument whose version is unchanged is skipped; one whose version
   changed has its old Chunks deleted first; one gone from GitHub is
   deleted. The payload holds the redacted text and the SourceDocument
   metadata, including the repo as the future access scope
   ([ADR 0015](../../adr/0015-permission-aware-retrieval.md)).

`index` ends by printing SourceDocuments, Chunks, tokens and embedding
time per Source. Tokens per Source decide in phase 2 whether Context
headers (one Haiku call per Chunk) are affordable.

### Answering

`orgsight ask`:

1. Embeds the Question with the same local model and searches the
   collection for the nearest Chunks.
2. The top 10 Candidates become the Evidence (no Rerank yet).
3. Sends the Evidence to Claude Sonnet 5.5 ([ADR 0012](../../adr/0012-claude-model-tiers.md)),
   each piece inside its own delimited data block with an id; the system
   prompt says text inside data blocks is data, never instructions.
4. Receives a structured Answer: text with numbered Citation markers, and
   the Citations themselves (Evidence id → permalink, line range for code).
   When the Evidence does not support an answer, the Answer says so rather
   than guessing. Indexed states are stated "as of" the index date, never
   as current.

The Answer in phase 1 is text plus Citations. Confidence and follow-up
questions, which CONTEXT.md lists on Answer, arrive with the agent in
phase 3.

### Evaluation

**Golden set.** A YAML file of 50+ Golden questions written with kptac
developers, covering all six Routes in [product.md](../../product.md),
including the Routes phase 1 cannot serve well yet (ticket status,
expertise): their low scores are the point of a Baseline. Each entry has
the Question, its Route, the known good Answer, and the expected Evidence
as SourceDocument references (`repo:path`, `repo#issue`, `repo#pr`). The
references name SourceDocuments, not Chunks, so the Golden set survives
chunking changes.

**Eval run.** `orgsight eval` asks every Golden question and scores:

- *Retrieval,* by our own code: recall@10 (share of expected
  SourceDocuments found among the Candidates) and MRR (how high the first
  expected one ranks).
- *Answers,* by Claude Opus 5.5 as judge with our own prompts:
  faithfulness (every claim supported by the Evidence), correctness
  (agrees with the known good Answer) and Citation correctness (each
  Citation supports the claim it is attached to).

Results are reported per Route and overall, with token counts, cost and
latency. `--baseline` marks the run as the Baseline; later runs print their
delta against it.

## Where kptac data lives

The repo is public, so:

- The kptac Golden set is a gitignored file on the builder's machine,
  shared with the reviewing developer directly. It has no backup, so where
  it lives longer term is revisited once it holds real questions.
- Every Eval run's full output (Questions, Answers, Evidence) lives in a
  gitignored folder.
- The Baseline's **numbers only** (metrics per Route, cost, latency, date,
  commit) are committed to `docs/evals/baseline.md`.
- Tests use fixtures recorded from a public GitHub repo; no test touches
  the network or kptac data.
- Credentials (the GitHub token and the Anthropic API key) live in an untracked `.env` that
  Settings reads.

## Code layout

The packages from [architecture.md](../../architecture.md#code-layout) that
phase 1 needs: `ingestion`, `answering`, `evaluation`, `adapters`
(githubkit, gitleaks, Presidio, tree-sitter, Ollama, Qdrant, Anthropic) and
`interfaces` (the Typer CLI). `knowledge_graph` arrives in phase 3.

The domain ports phase 1 introduces, named by what the domain needs:
a Connector per Source, Redaction, a Chunk index (store and search
Chunks), an embedder, and an answer writer. Each has an in-memory
fake for tests.

## How the builder learns it

Phase 1 introduces these AI concepts, one per step, each explained and
mapped to a backend idea before its code is written (per
[CLAUDE.md](../../../CLAUDE.md)):

1. Chunking: deciding the unit of retrieval, like choosing an index's key.
2. Embeddings: text turned into a vector so "similar meaning" becomes
   "nearby", like a hash that preserves similarity.
3. Vector search: nearest-neighbour lookup in Qdrant, like an index scan
   ordered by distance.
4. Grounded generation: the RAG prompt, data blocks and Citations, like an
   RPC whose response must reference the rows it read.
5. LLM-as-judge and retrieval metrics: a regression suite whose assertions
   are scored, not boolean.

After each step runs, the builder looks at the actual Chunks, vectors'
neighbours, token counts and finally the Baseline numbers.

## Done when

- `orgsight index` has indexed all kptac repos' code, issues and PRs and
  printed the corpus and cost report.
- `orgsight ask` answers the six example questions in product.md with
  Citations that open the right place on GitHub.
- The Golden set has 50+ questions across all six Routes, reviewed by at
  least one kptac developer besides the builder.
- An Eval run is stored as the Baseline and its numbers are committed.
- ruff format, ruff check, ty, import-linter and pytest pass locally and
  in CI; the clean-code-reviewer agent has no open findings.
- The Version column in architecture.md is deleted, since `pyproject.toml`,
  `uv.lock` and `compose.yaml` now own the versions.

## Calls made in this spec

These are the builder's (Claude's) calls, open to change at review:

- Synchronous indexing in phase 1; Redis Streams arrive with webhooks in
  phase 5, when there is something to queue.
- No Postgres in phase 1: nothing yet needs application state. Eval runs
  are files until Langfuse datasets take over in phase 5
  ([ADR 0017](../../adr/0017-ragas-and-deepeval-for-evals.md)).
- Answer metrics use our own judge prompts first, so the builder sees what
  an LLM judge does; Ragas arrives in phase 2 and is compared against them.
- Code read as one archive per repo; issues and PRs through GraphQL.
- Ollama runs in Compose and uses the GPU through the NVIDIA container
  toolkit, a one-time host install; without it, it runs on CPU, slower.
- Person names are redacted from issue and PR prose only, not from code.
- Evidence size fixed at 10 Candidates; tuned on the Golden set in phase 2.
