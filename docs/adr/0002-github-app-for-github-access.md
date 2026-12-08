# 0002. Read GitHub through a GitHub App with githubkit

Date: 2026-12-07
Status: Accepted

## Context
OrgSight reads code, issues, PRs, reviews, commits, Projects, discussions
and wikis across 37 repos, reacts to changes, and must check what each
Asker may read. A personal token hit the search rate limit during discovery.

## Decision
A GitHub App installed on the kptac org, used through `githubkit` (typed
REST and GraphQL clients). Webhooks deliver changes; installation tokens
read data; user-to-server tokens check an Asker's permissions. Phase 1 uses
a fine-grained personal token until the App exists in phase 5.

## Alternatives considered
- **Personal token with polling:** lower rate limits, no webhooks, and no way
  to check another user's access.

## Consequences
GitHub API shapes live only inside Connectors. The App needs org-admin
approval to install.
