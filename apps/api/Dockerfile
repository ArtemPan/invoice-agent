FROM python:3.15-slim AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY apps/api/pyproject.toml apps/api/pyproject.toml
RUN uv sync --frozen --no-dev --package invoice-agent --no-install-workspace

COPY apps/api apps/api
RUN uv sync --frozen --no-dev --package invoice-agent --no-editable


FROM python:3.15-slim

RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/storage/documents \
    && chown -R app /app/storage
WORKDIR /app

COPY --from=build /app/.venv /app/.venv
COPY apps/api/alembic.ini apps/api/alembic.ini
COPY apps/api/migrations apps/api/migrations

ENV PATH="/app/.venv/bin:$PATH" STORAGE_DIR=/app/storage/documents PYTHONUNBUFFERED=1
USER app
EXPOSE 8000

CMD ["sh", "-c", "alembic -c apps/api/alembic.ini upgrade head && uvicorn invoice_agent.api.app:create_app --factory --host 0.0.0.0 --port 8000"]
