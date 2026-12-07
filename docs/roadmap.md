# OrgSight: roadmap

Each phase ships something usable and measured. A phase gets its
implementation plan in `docs/superpowers/plans/` when it starts, not
before: the previous phase's Eval runs decide its details. A phase needing
new design gets a short spec in `docs/superpowers/specs/` first.

| Phase | Weeks | Status |
| --- | --- | --- |
| 1. Foundation and Baseline | 1–2 | next |
| 2. Retrieval quality | 3–4 | |
| 3. Knowledge graph and agent | 5–7 | |
| 4. Interfaces | 8 | |
| 5. Production hardening | 9–10 | |
| 6. Portfolio packaging | 11 | |
| 7. Later | — | |

1. **Foundation and Baseline.** Connector port; code, issues and PRs
   Connectors; Redaction; source-aware chunking; dense embeddings; naive
   retrieve-then-answer with Citations; CLI. Collect 50+ Golden questions
   across all six Routes with kptac developers. **Measure the Baseline.**
2. **Retrieval quality.** Hybrid search, Rerank, Context headers,
   Summaries, metadata filters. Retrieval eval in CI. Publish metric deltas
   against the Baseline.
3. **Knowledge graph and agent.** Commits, Projects, discussions and wikis
   Connectors; the graph of code, tickets, PRs, people and services; Routes;
   agent with graph, code and Live fact tools.
4. **Interfaces.** MCP server, streaming API, Streamlit UI with sources and
   linked-items view, conversation memory.
5. **Production hardening.** GitHub App webhooks and reconciliation,
   permission-aware Retrieval, Langfuse tracing, semantic cache, Feedback,
   cost and latency dashboards, Terraform and Docker Compose deploy.
6. **Portfolio packaging.** Public README, architecture diagram, eval
   results, demo video. The public demo runs on open-source orgs so no kptac
   data leaves the company.
7. **Later.** More Connectors (Sentry, Slack, Notion) as kptac needs them.
