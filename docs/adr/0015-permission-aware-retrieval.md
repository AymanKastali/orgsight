# 0015. Filter Retrieval by what the Asker can read

Date: 2026-12-07
Status: Accepted

## Context
An Asker must never see content from repos or boards they cannot access on
GitHub.

## Decision
Each Chunk and Entity stores its access scope. Retrieval filters by the
Asker's GitHub permissions inside the search query, not after it.

## Alternatives considered
- **Filtering after retrieval:** easy to bypass by mistake, and top-k fills
  with unreadable items.
- **One index per permission group:** duplicates data.

## Consequences
The Asker's identity is required on every Question. Permission lookups are
cached briefly.
