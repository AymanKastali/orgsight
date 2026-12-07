# 0017. Evaluate with Ragas, DeepEval and our own retrieval metrics

Date: 2026-12-07
Status: Proposed

## Context
Every change to chunking, embeddings, retrieval, prompts or the agent must
show its effect in numbers against the Baseline.

## Decision
Ragas for RAG metrics (faithfulness, context precision and recall),
DeepEval for a pytest-style CI gate and agent metrics, and our own recall@k
and MRR. The Golden set lives in Langfuse datasets. Opus 5.5 is the judge.

## Alternatives considered
- **Promptfoo:** strong for prompt testing, weaker for retrieval metrics.

## Consequences
CI runs the retrieval eval on every relevant change and reports the delta.

## Sources
- [Best RAG Evaluation Tools in 2026 (FutureAGI)](https://futureagi.com/blog/best-rag-evaluation-tools-2026/)
- [DeepEval vs RAGAS vs Langfuse 2026 (NeuralWired)](https://neuralwired.com/2026/07/24/deepeval-vs-ragas-vs-langfuse-2026/)
