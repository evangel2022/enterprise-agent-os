# Phase 1-A backend container.
# Build from the repository root:
#   docker build -f apps/api/Dockerfile .

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1

WORKDIR /app

RUN python -m pip install --no-cache-dir uv==0.12.3 \
  && groupadd --system --gid 10001 eaos \
  && useradd --system --uid 10001 --gid eaos --home-dir /app --shell /usr/sbin/nologin eaos

COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY backend/app ./app
COPY backend/alembic.ini ./alembic.ini
COPY backend/migrations ./migrations
COPY --chmod=755 apps/api/entrypoint.sh /entrypoint.sh

ENV PATH="/app/.venv/bin:${PATH}"

USER 10001:10001

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
