# Stage 1 has the build tools. Nothing from it is kept except /opt/venv.
FROM python:3.13-slim AS build
# uv, pinned to one version so every build is the same
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /usr/local/bin/uv
# The virtualenv lives outside /app, so the dev volume mount can't hide it
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
# Dependencies first: this layer is cached until pyproject.toml or uv.lock change
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Stage 2 is what runs in production.
FROM python:3.13-slim
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 appuser
# Local photos only. Here so that the Compose volume belongs to appuser
RUN install -d -o appuser /home/appuser/photos
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
# Named folders, never "COPY . .", so a forgotten .env can't get in
COPY questbank ./questbank
COPY migrations ./migrations
COPY alembic.ini ./
USER appuser
EXPOSE 8000
# A list, not a string: uvicorn itself gets SIGTERM and finishes open requests.
# No access log, because RequestIdMiddleware already writes one line per request.
CMD ["uvicorn", "questbank.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--timeout-graceful-shutdown", "20"]
