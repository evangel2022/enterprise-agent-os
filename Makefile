SHELL := /bin/sh
.DEFAULT_GOAL := help

.PHONY: help install env up down migrate backend console test test-e2e lint typecheck build verify screenshots clean

help: ## Show available commands
	@awk 'BEGIN {FS = ":.*##"; printf "Enterprise Agent OS\n\nUsage: make <target>\n\n"} /^[a-zA-Z0-9_-]+:.*?##/ { printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

env: ## Create local .env with generated password (PowerShell helper)
	pwsh -NoProfile -File scripts/bootstrap.ps1

install: ## Install frontend and backend dependencies
	pnpm install --frozen-lockfile
	uv sync --directory backend --frozen

up: ## Start PostgreSQL, Redis, and OPA
	docker compose up -d postgres redis opa

up-full: ## Start the full stack including API and Console containers
	docker compose --profile app up -d --build

down: ## Stop all local services
	docker compose --profile app down

migrate: ## Apply database migrations
	uv run --directory backend alembic upgrade head

backend: ## Run FastAPI locally with reload
	pnpm backend:dev

console: ## Run the Vite console locally
	pnpm dev

lint: ## Lint frontend and backend
	pnpm lint
	uv run --directory backend ruff check .
	uv run --directory backend ruff format --check .

typecheck: ## Type-check TypeScript packages
	pnpm typecheck

build: ## Build the production Console
	pnpm build

test: ## Run Vitest and pytest
	pnpm test
	uv run --directory backend pytest

test-e2e: ## Run Playwright against the local stack
	pnpm test:e2e

verify: ## Run all non-E2E quality gates
	pnpm format:check
	pnpm lint
	pnpm typecheck
	pnpm test
	pnpm build
	uv run --directory backend ruff check .
	uv run --directory backend ruff format --check .
	uv run --directory backend pytest

screenshots: ## Capture actual Console screenshots
	pnpm screenshots

clean: ## Remove local build/test artifacts (does not delete .env or services)
	pnpm -r --if-present clean
	rm -rf apps/console/test-results apps/console/playwright-report apps/console/dist coverage
