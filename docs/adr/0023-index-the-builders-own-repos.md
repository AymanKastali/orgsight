# 0023. Index the builder's own repos, not the kptac org

Date: 2026-12-09
Status: Accepted

## Context
OrgSight was designed for the kptac GitHub org: kptac developers as Askers,
kptac approval for any provider that sees its code, a Golden set written
with kptac developers. The builder has decided OrgSight will not target
kptac. It targets the repos the builder owns on GitHub: 30 repos (5
private), about 130 issues, 270 pull requests, 1,100 commits and 6
Projects boards, measured on 2026-12-09.

## Decision
OrgSight indexes the repos the builder's GitHub account owns. The token is
a read-only fine-grained token owned by the builder, covering all of those
repos. The builder is the Asker and writes the Golden set alone. Private
repos' code, issues and answers stay off this public repo; the public demo
runs on the builder's public repos.

## Alternatives considered
- **Keep kptac as the target:** the original design, dropped by the
  builder.
- **Index public open-source orgs only:** no private data at all, but the
  builder would not use it day to day.

## Consequences
No org admin approval, and repo listing uses the user's repos instead of an
org's. The corpus is about a tenth of kptac's, so indexing is fast and the
Golden set is smaller to source; the issue and ticket Routes have little
data (issues sit in 5 repos), and the expertise Route has few authors
besides the builder. Their low scores are expected, not bugs. Redaction
still runs: issues and PRs can hold other people's names, emails and
pasted secrets. ADR 0021's reason for local embeddings (kptac had not
approved Voyage) no longer applies; the decision stands, since it keeps
private repos' code on the machine at no cost, and phase 2 compares hosted
models anyway. Older ADRs that say "kptac" now mean the builder's repos.
