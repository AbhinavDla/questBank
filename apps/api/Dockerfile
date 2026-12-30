FROM python:3.13-slim

# uv, pinned to one version so every build is the same
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /usr/local/bin/uv

# Keep the virtualenv outside /app, so the dev volume mount can't hide it
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first: this layer is cached until pyproject.toml or uv.lock change
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Then the code, which changes often
COPY . .

# Don't run as root
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["/opt/venv/bin/uvicorn", "questbank.main:app", "--host", "0.0.0.0", "--port", "8000"]