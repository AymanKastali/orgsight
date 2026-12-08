# 0012. Use Claude in three tiers through the Anthropic API

Date: 2026-12-07
Status: Accepted

## Context
kptac already approves Claude. Calls range from cheap and frequent (Context
headers, routing) to rare and hard (complex questions, eval judging).

## Decision
The `anthropic` SDK against the Anthropic API directly: Haiku 5.5 for
Context headers and routing, Sonnet 5.5 for the agent and Answers, Opus 5.5
for hard questions and as eval judge. Prompt caching on stable prompt parts.

## Alternatives considered
- **One model for everything:** either too costly or too weak.
- **Cloud-hosted Claude (Bedrock, Vertex):** the stack is AWS-free.

## Consequences
Model choice per call is configuration, measured in cost and quality per
Eval run.
