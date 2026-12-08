# 0020. Deploy with Docker Compose on a Hetzner VM

Date: 2026-12-07
Status: Accepted; secrets superseded by [0022](0022-secrets-in-an-untracked-env-file.md)

## Context
The builder ruled out AWS and Kubernetes. The same setup should run locally
and in production.

## Decision
Docker Compose on a Hetzner Cloud VM provisioned with Terraform (`hcloud`
provider). Caddy terminates HTTPS. SOPS keeps encrypted secrets in git.
GitHub Actions builds images, pushes them to GHCR, and runs
`docker compose pull && docker compose up -d` on the VM over SSH. A
production override file adds Caddy and the app images.

## Alternatives considered
- **Kubernetes:** ruled out by the builder.
- **AWS (ECS, Bedrock):** ruled out by the builder.

## Consequences
One VM is a single point of failure, acceptable for an internal tool. Any VM
with Docker can replace Hetzner.
