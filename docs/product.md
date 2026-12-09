# OrgSight: product

Status: approved 2026-12-07

What OrgSight is for and how we know it works. How it is built lives in
[architecture.md](architecture.md); why each choice was made lives in
[adr/](adr/).

## Intent

One place where the builder can ask anything about their own GitHub repos
they would otherwise dig for by hand: how a flow works, why code changed,
what a ticket's status is, who touched an area, what broke last time.
Answers are grounded in the repos' own engineering knowledge (code, tickets, issues, pull requests, reviews,
commits, discussions, docs) and link to their sources.

Two goals, both of which count:

1. **Portfolio.** A real, hands-on AI project that demonstrates current RAG
   and AI-engineering practice end to end: multi-source ingestion, knowledge
   graph, hybrid retrieval, agents, evaluation, observability and deployment.
2. **Real use on the builder's repos.** Replace digging through old code,
   issues and PRs by hand, and manual Claude-assisted searching.

## Questions it must answer

Each row is a Route; the Golden set covers all six.

| Route | Example | Main Sources |
| --- | --- | --- |
| Code understanding | "How does an order get paid end to end?" | code, code graph |
| Change history ("why") | "Why does the payment service retry 3 times?" | PRs, reviews, commits, linked issues |
| Tickets and status | "What's open on the QA board?" "Is the refund bug fixed?" | Projects, issues (live) |
| Bugs and incidents | "Has this error happened before and how was it fixed?" | issues, PRs, discussions |
| Expertise | "Who knows the user service best?" | commit, PR and review authorship |
| Onboarding and docs | "How do I run the booking service locally?" | READMEs, wikis, compose files, discussions |

## Non-goals

- Writing or modifying code, or creating or updating tickets: read-only in v1.
- Training or fine-tuning models.

## Anti-goals (failure even if it "works")

- Confident answers without Citations, or Citations that do not support the
  claim.
- Stale facts presented as current (a ticket shown open that closed yesterday).
- An Asker seeing content from repos or boards they cannot access on GitHub.
- Secrets or personal data from repos and tickets leaking into prompts, logs
  or answers.
- A demo that only works on hand-picked questions, with no measured quality.

## How we know it works

- A Golden set of 50+ questions across all six Routes, written by the
  builder, each with its known good Answer and Evidence.
- Every Eval run reports retrieval metrics (recall@k, MRR) and answer metrics
  (faithfulness, correctness, Citation correctness) against the Baseline.
- Target numbers are set after the phase 1 Baseline exists; before that any
  number would be a guess.

## Capabilities the portfolio must show

Each one is described in [architecture.md](architecture.md) and justified in
an ADR.

1. Pluggable Connectors with one SourceDocument shape.
2. Event-driven incremental Sync with reconciliation.
3. Redaction before indexing.
4. Source-aware chunking.
5. Contextual retrieval (Context headers).
6. Hierarchical Summaries.
7. Knowledge graph, deterministic links first.
8. Hybrid retrieval with fusion and metadata filters.
9. Reranking.
10. Routing and question decomposition.
11. Agentic retrieval with a step and token budget.
12. Live facts from GitHub beside indexed knowledge.
13. Temporal awareness: recency weighting, "as of" stamps.
14. Grounded, typed Answers with Citations.
15. Conversation memory.
16. MCP server.
17. Permission-aware retrieval.
18. Prompt-injection hygiene.
19. Evaluation-driven development with a CI gate.
20. LLM observability.
21. Feedback loop into evals.
22. Cost and latency engineering.
23. Infrastructure as code and CI/CD.

## Knowledge sources

Measured in the builder's GitHub account on 2026-12-09
([ADR 0023](adr/0023-index-the-builders-own-repos.md)); totals only, so no
private repo is named here.

| Source | Volume |
| --- | --- |
| Code | 30 repos (5 private), mostly Python and Go, some C++, JavaScript and HTML |
| Issues | ~130, in 5 repos |
| Pull requests + reviews | ~270 |
| Commits | ~1,100 on default branches: messages, authors, files touched |
| Projects (tickets) | 6 boards |
| Discussions | none yet |
| Wikis, READMEs, docs folders | all repos; wiki content not yet verified |
| Releases, Actions runs | all repos: "when did X ship", "why is CI failing" |

Possible later (a guess, not confirmed): Sentry, Slack, Notion. Each would be
a new Connector, not a redesign.

## Product constraints

- **Confidentiality.** Private repos' code, issues and answers stay off
  this public repo. The public demo runs on the builder's public repos.
- **Personal data.** Issues and PR comments can contain other people's
  names, emails and pasted secrets. Redaction runs before indexing, and the expertise Route
  uses only GitHub authorship the Asker can already see.
- **Ticket freshness.** Status questions use Live facts, never the index alone.
