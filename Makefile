# Everyday commands. Run `make` to list them.
.DEFAULT_GOAL := help
.PHONY: help hooks stores stores-gpu stores-down embedding-model format checks

EMBEDDING_MODEL := qwen3-embedding:4b

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-16s %s\n", $$1, $$2}'

hooks: ## Run gitleaks and the checks before every commit
	git config core.hooksPath .githooks

stores: ## Start Qdrant and Ollama, Ollama on the CPU
	docker compose up -d

stores-gpu: ## Start Qdrant and Ollama, Ollama on the NVIDIA GPU
	docker compose -f compose.yaml -f compose.gpu.yaml up -d

stores-down: ## Stop Qdrant and Ollama, keeping their data
	docker compose down

embedding-model: ## Pull the embedding model into Ollama
	docker compose exec ollama ollama pull $(EMBEDDING_MODEL)

format: ## Format the code
	uv run ruff format

checks: ## Run the checks CI runs
	uv run ruff format --check
	uv run ruff check
	uv run ty check
	uv run lint-imports
	uv run pytest
