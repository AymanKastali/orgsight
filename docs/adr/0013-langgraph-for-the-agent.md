# 0013. Build the agent with LangGraph

Date: 2026-12-07
Status: Accepted

## Context
The agent routes a Question, calls retrieval and live tools in a loop with
a step and token budget, and produces a typed Answer. It must be easy to
trace and test.

## Decision
LangGraph with `langchain-anthropic`: the router, tools and answer step are
an explicit state graph. Conversation memory uses
`langgraph-checkpoint-postgres`; Answers are Pydantic models. A hand-written
loop on the plain Anthropic SDK comes first, so the framework replaces
something already understood.

## Alternatives considered
- **Pydantic AI:** simpler API, less in demand in job postings.
- **Hand-written loop only:** fine to learn on, but no checkpointing or
  graph tracing.

## Consequences
LangGraph types stay inside the agent adapter; the domain sees ports.

## Sources
- [AI Agent Framework Comparison 2026 (nomadx)](https://nomadx.ae/ai-agent-framework-comparison-2026/)
- [Top Agentic AI Frameworks in 2026 (FutureAGI)](https://futureagi.com/blog/agentic-ai-frameworks-2025/)
- [AI Agent Engineer Job Postings 2026 (CareerML)](https://careerml.com/blog/2026-11-12-ai-agent-engineer-job-postings-skills-employers-list-in-2026/)
