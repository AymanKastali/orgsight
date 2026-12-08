# 0021. Embed locally with Qwen3-Embedding served by Ollama

Date: 2026-12-07
Status: Accepted
Supersedes: [0007](0007-voyage-embeddings-per-source-kind.md)

## Context
Embedding sends every Chunk, including nearly all kptac source code, to the
embedding provider. kptac has approved Claude, not Voyage. The builder wants
kptac data to stay on their machine for embeddings until hosted options
are discussed. The builder's laptop has an 8 GB NVIDIA GPU.

## Decision
One open-weights model, `qwen3-embedding:4b`, served by Ollama from
`compose.yaml` and called through the `ollama` Python client. It embeds
code and prose Chunks alike, so all Chunks share one Qdrant collection.
Ollama uses the GPU when the NVIDIA container toolkit is installed and
falls back to CPU otherwise.

## Alternatives considered
- **Voyage (`voyage-code-4` + a text model), ADR 0007:** strong on code,
  but sends kptac code to a provider kptac has not approved.
- **Other hosted APIs (OpenAI, Google):** the same approval problem.
- **`sentence-transformers` in-process:** pulls PyTorch into the app and
  ties the model to the app's process; Ollama keeps it behind a small HTTP
  API that a hosted provider could later replace.
- **`qwen3-embedding:0.6b` / `8b`:** the 0.6B model is weaker; the 8B model
  leaves little GPU memory spare. 4B fits comfortably.

## Consequences
No embedding cost and no data leaves the machine. Indexing speed depends on
local hardware. One vector space means no cross-model fusion. The model is
multilingual, so non-English tickets embed too. Phase 2 compares this model
against hosted ones on the Golden set; a switch is a new ADR.
