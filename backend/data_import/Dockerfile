# ---- builder stage ----
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# osmium needs these system libs at build time
RUN apt-get update && apt-get install -y --no-install-recommends \
    libboost-program-options-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/app/pyproject.toml backend/app/uv.lock* ./
RUN uv sync --no-dev

COPY backend/data_import/*.py ./

# ---- runtime stage: minimal image ----
FROM python:3.12-slim AS runtime

# osmium needs this lib at runtime only
RUN apt-get update && apt-get install -y --no-install-recommends \
    libboost-program-options1.83.0 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home appuser
WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/*.py ./

ENV PATH="/app/.venv/bin:$PATH"
USER appuser

# Runs the full pipeline: download -> extract -> load
CMD ["sh", "-c", "uv run python download_data.py && uv run python extract_amenities.py && uv run python load_to_mongo.py"]
