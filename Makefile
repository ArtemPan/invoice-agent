.PHONY: install db up down migrate revision run samples eval showcase api-types lint format typecheck test check web web-check

install:
	uv sync
	cd apps/web && pnpm install

db:
	docker compose up -d --wait db

up:
	docker compose up -d --build --wait

down:
	docker compose down

migrate:
	cd apps/api && uv run alembic upgrade head

revision:
	cd apps/api && uv run alembic revision --autogenerate -m "$(m)"

run:
	uv run uvicorn invoice_agent.api.app:create_app --factory --reload --port 8000

samples:
	uv run invoice-factory --out data/samples

eval:
	uv run invoice-agent evaluate --model $(or $(model),gemini-3.5-flash-lite)

showcase:
	uv run invoice-agent seed-showcase

api-types:
	uv run invoice-agent openapi
	cd apps/web && pnpm api-types

web:
	cd apps/web && pnpm dev

web-check:
	cd apps/web && pnpm lint && pnpm typecheck && pnpm test

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .
	uv run ruff check --fix .

typecheck:
	uv run pyright

test:
	uv run pytest

check: lint typecheck test
