# OrgSight

A RAG assistant that answers developer questions from a GitHub org's code,
issues and pull requests, with Citations that open the right place on GitHub.
What it is for: [docs/product.md](docs/product.md). How it is built:
[docs/architecture.md](docs/architecture.md).

## Run locally

`make` lists the everyday commands.

Start Qdrant and Ollama. With an NVIDIA GPU and the NVIDIA Container Toolkit
installed:

```bash
make stores-gpu
```

Without a GPU (Ollama runs on CPU, slower):

```bash
make stores
```

Pull the embedding model once:

```bash
make embedding-model
```

Put the credentials (`GITHUB_TOKEN`, `ANTHROPIC_API_KEY`) in an untracked
`.env`:

```bash
cp .env.example .env
```

Then index and ask:

```bash
uv run orgsight index --repo pallets/markupsafe
uv run orgsight ask "How does escape handle objects with an __html__ method?"
```

## Checks

```bash
make checks
```

Run them before every commit, with gitleaks on the staged changes, once per
clone:

```bash
make hooks
```
