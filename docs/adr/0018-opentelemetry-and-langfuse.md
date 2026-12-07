# 0018. Trace with OpenTelemetry into self-hosted Langfuse

Date: 2026-12-07
Status: Proposed

## Context
Debugging a bad Answer needs every Retrieval, tool and model call with its
latency, tokens and cost. kptac data must stay on our server.

## Decision
OpenTelemetry GenAI traces exported to a self-hosted Langfuse, with its
LangGraph callback integration.

## Alternatives considered
- **LangSmith:** hosted by a vendor, so data leaves our server.

## Consequences
Langfuse runs in Compose. Traces pass through Redaction like everything else.

## Sources
- [Best LLM Evaluation and Observability Tools in 2026 (VOCSO)](https://www.vocso.com/blog/best-llm-evaluation-and-observability-tools/)
