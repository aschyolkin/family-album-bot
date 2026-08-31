FROM python:3.12.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_COMPILE_BYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg dumb-init ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 app
WORKDIR /app
COPY pyproject.toml ./
COPY uv.lock ./
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./
RUN pip install "uv==0.12.7" \
    && uv sync --frozen --no-editable --no-dev \
    && rm -rf /root/.cache/uv
COPY scripts/entrypoint.sh /entrypoint.sh
RUN chmod 0555 /entrypoint.sh && chown -R app:app /app
USER app
ENTRYPOINT ["/usr/bin/dumb-init", "--", "/entrypoint.sh"]
CMD ["python", "-m", "app.main"]
