FROM python:3.14-slim

WORKDIR /app

# Install system dependencies required for compiling packages like asyncpg / cryptography
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    libpq-dev \
    && rm -rf /var/lib/apt-get/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt

COPY config.py .
COPY app/ ./app/
COPY tests/ ./tests/

# Create a non-privileged user and group with explicit IDs
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/sh -m appuser

# Grant ownership of the application directory to the non-root user
RUN chown -R appuser:appgroup /app

# Switch to the non-privileged user
USER appuser

# Expose non-privileged port
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
