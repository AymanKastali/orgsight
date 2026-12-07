# 0019. Cache Answers by meaning with RedisVL

Date: 2026-12-07
Status: Proposed

## Context
Developers ask the same question in different words; repeating Retrieval
and model calls costs money and seconds.

## Decision
A semantic cache on Redis via RedisVL, keyed by Question meaning and the
Asker's access scope. Questions needing Live facts bypass it.

## Alternatives considered
- **Exact-match cache:** misses paraphrases.

## Consequences
The cache similarity threshold and TTL are tuned on the Golden set.
