# syntax=docker/dockerfile:1.7
ARG PYTHON_VERSION=3.14

FROM python:${PYTHON_VERSION}-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY core/pyproject.toml core/pyproject.toml
COPY plate-recognizer/pyproject.toml plate-recognizer/pyproject.toml
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project --package core

COPY core/src core/src
COPY scripts/ scripts/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --package core

FROM python:${PYTHON_VERSION}-slim AS runtime
RUN useradd --system --uid 1001 --no-create-home app
WORKDIR /app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --from=builder --chown=app:app /app/core /app/core
COPY --from=builder --chown=app:app /app/scripts /app/scripts
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 1001
ENTRYPOINT ["python", "-m", "core.main"]
CMD ["api"]
