# 0022. Keep secrets in an untracked .env file

Date: 2026-12-08
Status: Accepted
Supersedes: the secrets part of [0020](0020-docker-compose-on-hetzner.md)

## Context
OrgSight has one builder, one laptop and one VM, and two secrets: the GitHub
token and the Anthropic API key. ADR 0020 kept them SOPS-encrypted in git,
which adds two tools, a key to back up and a wrapper around every command.
The builder wants the simplest setup.

## Decision
Secrets live in a plaintext `.env` that git ignores. A committed
`.env.example` lists the variable names with no values. Settings
(pydantic-settings) and Docker Compose read `.env` directly. On the VM,
`.env` is copied over once by hand.

## Alternatives considered
- **SOPS + age, ADR 0020:** secrets versioned and backed up in git, but more
  tooling than two secrets need.
- **A secrets manager (Vault, a cloud service):** another service to run,
  and AWS is ruled out.

## Consequences
No extra tools; commands run as plain `uv run`. Secrets are not backed up
or versioned: losing `.env` means re-creating the token and key. `.gitignore`
and gitleaks in CI are the guard against committing them. Revisit when a
second person or a CI job needs the secrets.
