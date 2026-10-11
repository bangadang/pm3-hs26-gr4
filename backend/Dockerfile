# Build context is the repo ROOT, not ./backend — so we can also pull in
# ../frontend. docker-compose and render.yaml both set context accordingly.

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
# Flask app uses template_folder="../../frontend/templates" (resolves to /frontend)
COPY frontend /frontend

ENV PATH="/app/.venv/bin:$PATH" \
    FLASK_APP=app:create_app \
    PYTHONUNBUFFERED=1 \
    PORT=5000

USER appuser
EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import os, requests; requests.get(f'http://localhost:{os.environ.get(\"PORT\", \"5000\")}/health', timeout=2)" || exit 1

# Shell form so ${PORT} is interpolated at container start (Render injects $PORT).
# Full path avoids PATH-related surprises when CMD runs under /bin/sh -c.
CMD /app/.venv/bin/gunicorn -b 0.0.0.0:${PORT} -w 4 "app:create_app()"
