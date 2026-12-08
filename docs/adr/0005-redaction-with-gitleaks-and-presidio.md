# 0005. Redact with gitleaks and Presidio before indexing

Date: 2026-12-07
Status: Accepted

## Context
Repos and tickets contain secrets and personal data. Anything embedded,
sent to an LLM or stored can leak in answers, logs or traces.

## Decision
Redaction runs on every SourceDocument before chunking: gitleaks finds
secrets, Microsoft Presidio finds personal data. Bot comments (CI bots,
dependabot) are filtered out at the same step.

## Alternatives considered
- **`detect-secrets`:** similar coverage; gitleaks has the larger, more
  actively maintained rule set.
- **Redacting only at answer time:** secrets would already be in the index
  and in LLM calls.

## Consequences
GitHub authorship (who wrote a commit) stays, since the expertise Route
needs it and GitHub already shows it to the Asker. Redaction misses become
eval cases.
