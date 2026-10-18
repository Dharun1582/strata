# syntax=docker/dockerfile:1
# Strata: one image with the API and the built frontend.
# Build from the repository root:  docker build -t strata .

# ---- frontend ------------------------------------------------------------------
FROM node:22-slim AS frontend
WORKDIR /src
COPY strata/package.json strata/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY strata/ ./
RUN npm run build

# ---- API -----------------------------------------------------------------------
FROM python:3.13-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.12.13 /uv /usr/local/bin/uv
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# Dependencies first, so code changes don't reinstall them.
COPY strata-api/pyproject.toml strata-api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY strata-api/app ./app
RUN uv sync --frozen --no-dev

COPY --from=frontend /src/dist ./static

RUN useradd --system --uid 10001 --no-create-home strata
USER strata

# Cloud Run sets PORT. One process: rate limits and the thumbnail queue live in memory.
ENV PATH="/app/.venv/bin:$PATH" \
    STATIC_DIR=/app/static \
    PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --timeout-graceful-shutdown 20"]
