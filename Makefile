.PHONY: install db up down migrate revision run samples eval lint format typecheck test check

install:
	uv sync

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
	uv run invoice-agent evaluate --model gemini-3.5-flash-lite
	uv run invoice-agent evaluate --model gemini-3.5-flash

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
