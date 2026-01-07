# Multi-stage build for smaller image
FROM python:3.11-slim as builder

WORKDIR /app

# Install dependencies
COPY requirements-duckdb.txt .
RUN pip install --user --no-cache-dir -r requirements-duckdb.txt

# Final stage
FROM python:3.11-slim

WORKDIR /app

# Copy dependencies from builder
COPY --from=builder /root/.local /root/.local

# Copy application
COPY src/ ./src/
COPY configs/ ./configs/

# Make sure scripts in .local are usable
ENV PATH=/root/.local/bin:$PATH

# CLI entrypoint
ENTRYPOINT ["python", "-m", "src.config_loader"]

# Default config
CMD ["configs/prod.yaml"]
