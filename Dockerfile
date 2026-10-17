# API image: the framework and the hospital app. The web app deploys separately (Vercel).
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY apps/doseframe-hospital/pyproject.toml apps/doseframe-hospital/pyproject.toml
COPY apps/doseframe-hospital/src apps/doseframe-hospital/src
RUN uv sync --frozen --no-dev --package doseframe-hospital
ENV PATH="/app/.venv/bin:$PATH" \
    DOSEFRAME_DATABASE_URL="sqlite:////data/doseframe.sqlite3" \
    DOSEFRAME_SEED_ON_START="true" \
    PYTHONUNBUFFERED="1"
EXPOSE 8080
CMD ["doseframe-hospital", "serve", "--host", "0.0.0.0", "--port", "8080"]
