# Build context is the repo root (docker compose and render.yaml both set
# `context: .`) so that frontend/ can be copied into the image.

# ---- builder stage: resolve & install deps with uv ----
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copy dependency files first -> Docker layer caching:
# this layer only rebuilds when pyproject.toml/uv.lock change.
COPY backend/app/pyproject.toml backend/app/uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

# Now copy source and install the project itself
COPY backend/app ./app
RUN uv sync --frozen --no-dev \
    && python -m compileall app/ -q

# ---- runtime stage: slim image, no uv, no build tools ----
FROM python:3.12-slim AS runtime

RUN useradd --create-home appuser
WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/app /app/app
# Flask resolves ../../frontend relative to /app/app -> /frontend
COPY frontend /frontend

ENV PATH="/app/.venv/bin:$PATH" \
    FLASK_APP=app:create_app \
    PYTHONUNBUFFERED=1 \
    PORT=5000

USER appuser
EXPOSE 5000

# PORT defaults to 5000 locally; Render injects its own value.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import os, requests; requests.get('http://localhost:%s/health' % os.environ['PORT'], timeout=2).raise_for_status()" || exit 1

CMD ["sh", "-c", "exec gunicorn -b 0.0.0.0:${PORT} -w ${WEB_CONCURRENCY:-2} 'app:create_app()'"]
