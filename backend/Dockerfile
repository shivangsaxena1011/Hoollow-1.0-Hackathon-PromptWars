FROM python:3.13-slim

WORKDIR /app

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser -m appuser

# Install uv and sync pinned dependencies from uv.lock
RUN pip install --no-cache-dir uv==0.5.31

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

# Copy application code
COPY alembic.ini ./
COPY app ./app
COPY tests ./tests

RUN mkdir -p /app/storage/quarantine /app/storage/validated && \
    chown -R appuser:appuser /app

USER appuser

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
