# syntax=docker/dockerfile:1
FROM oven/bun:1.4.5 AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/bun.lock ./
RUN bun install --frozen-lockfile
COPY frontend/ ./
COPY assets/fonts/ /app/assets/fonts/
RUN bun run build

FROM ghcr.io/astral-sh/uv:0.13.13 AS uv

FROM python:3.14.10-slim AS backend
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app/backend
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
COPY backend/ ./
RUN uv sync --locked --no-dev

FROM python:3.14.10-slim AS runtime
# Dependencies are installed in the build stage; pip is not needed at runtime.
RUN python -m pip uninstall -y pip \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        libc6=2.41-12+deb13u6 \
        libssl3t64=3.5.10-1~deb13u1 \
        libzstd1=1.5.7+dfsg-1+deb13u1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system tessera && useradd --system --gid tessera --home-dir /app tessera \
    && install -d -o tessera -g tessera /run/tessera-proxy
WORKDIR /app/backend
COPY --from=backend /app/backend /app/backend
COPY --from=frontend /app/frontend/dist /app/frontend/dist
ENV PATH="/app/backend/.venv/bin:$PATH" \
    TESSERA_FRONTEND_DIST=/app/frontend/dist \
    PYTHONUNBUFFERED=1
USER tessera
CMD ["uvicorn", "tessera_backend.api.app:create_configured_app", "--factory", "--host", "127.0.0.1", "--port", "8080", "--no-proxy-headers", "--no-access-log"]
