# Build context: repo root — docker build -f apps/api/Dockerfile .
FROM python:3.12-slim AS base
WORKDIR /app

# cairosvg needs cairo+pango for the postcode-card PDF; Sora ships as the
# card's brand font (ẹ falls back to DejaVu per glyph, same as the site).
RUN apt-get update && apt-get install -y --no-install-recommends \
      libcairo2 libpango-1.0-0 libpangoft2-1.0-0 fontconfig fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY apps/api/assets/fonts /usr/share/fonts/truetype/adiresi
RUN fc-cache -f

COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv

COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY apps/api/app ./app
COPY apps/api/alembic.ini ./alembic.ini
COPY apps/api/migrations ./migrations
# /v1/widget.js resolves to <repo>/widget/dist in dev — /widget/dist in-container.
COPY apps/widget/dist /widget/dist

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000

# Same image serves both roles — ECS services override CMD for the worker.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
# worker:  ["arq", "app.workers.jobs.WorkerSettings"]
