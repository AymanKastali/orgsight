# 0016. Serve Questions over MCP, a streaming API and Streamlit

Date: 2026-12-07
Status: Proposed

## Context
kptac developers already use Claude Code; others want a web page. The
builder chose Streamlit for the UI.

## Decision
An MCP server (official `mcp` SDK) exposes the tools to Claude Code. A
FastAPI service streams Answers over SSE. A Streamlit app (chat, sources
panel, linked-items view) calls only the API. A CLI comes first, in phase 1.

## Alternatives considered
- **Next.js + TypeScript UI:** better UX, a second language; possible later
  because the UI only talks to the API.

## Consequences
All interfaces share one answering core; none holds business logic.
