FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --group api --group snapshots --no-install-project --no-cache

COPY openbb_steam/ ./openbb_steam/
RUN uv sync --locked --no-dev --group api --group snapshots --no-editable --no-cache \
    && openbb-build

CMD ["openbb-api", "--host", "0.0.0.0", "--port", "6900"]
