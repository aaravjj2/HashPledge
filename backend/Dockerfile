FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for coincurve (secp256k1)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency spec and install
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]"

# Copy application code
COPY . .

# Install the package
RUN pip install --no-cache-dir -e .

# Create data directory
RUN mkdir -p /data/miner_keys

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
