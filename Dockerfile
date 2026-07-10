FROM python:3.11-slim AS base

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Python deps
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]" 2>/dev/null || pip install --no-cache-dir -e .

# App code
COPY contextweaver/ contextweaver/

# Run
EXPOSE 8000
CMD ["uvicorn", "contextweaver.main:app", "--host", "0.0.0.0", "--port", "8000"]
