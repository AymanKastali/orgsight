# Architecture decision records

One file per decision, numbered in order. An ADR records why a choice was
made at the time; it is never rewritten. To change a decision, write a new
ADR, set the old one's status to `Superseded by NNNN`, and update
[architecture.md](../architecture.md).

Statuses: `Proposed` → `Accepted` → (`Superseded by NNNN` | `Deprecated`).

New ADRs copy this shape:

```markdown
# NNNN. Decision as a short imperative sentence

Date: YYYY-MM-DD
Status: Proposed

## Context
The forces at play: the problem, constraints, what matters.

## Decision
What we do, stated plainly.

## Alternatives considered
Each serious option and why it lost.

## Consequences
What becomes easier, what becomes harder, what we must now do.
```
