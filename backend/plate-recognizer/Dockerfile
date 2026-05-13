# syntax=docker/dockerfile:1.7
ARG PYTHON_VERSION=3.14

FROM python:${PYTHON_VERSION}-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY plate-recognizer/pyproject.toml plate-recognizer/pyproject.toml
COPY core/pyproject.toml core/pyproject.toml
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project --package plate-recognizer

COPY plate-recognizer/src plate-recognizer/src
COPY plate-recognizer/config.json plate-recognizer/config.json
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --package plate-recognizer

FROM python:${PYTHON_VERSION}-slim AS runtime
RUN useradd --system --uid 1001 --no-create-home app
WORKDIR /app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --from=builder --chown=app:app /app/plate-recognizer/src/plate_recognizer /app/plate_recognizer
COPY --from=builder --chown=app:app /app/plate-recognizer/config.json /app/config.json
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIETNAM_PARK_PLATE_RECOGNIZER_CONFIG_PATH=/app/config.json
USER 1001
ENTRYPOINT ["python", "-m", "plate_recognizer.main"]
