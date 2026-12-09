FROM ghcr.io/astral-sh/uv:0.13.1 AS uv
FROM python:3.11-slim AS app
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY satori satori
ENV SATORI_MODEL_DIR=/opt/satori/encoder
RUN python -m satori.embeddings --prepare
COPY migrations migrations
COPY alembic.ini .
RUN useradd --create-home satori
USER satori
CMD ["uvicorn","satori.api:app","--host","0.0.0.0","--port","8000"]
