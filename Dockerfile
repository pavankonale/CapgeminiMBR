# Multi-stage build for AWS Bedrock AgentCore with AG-UI protocol
# Python 3.13 runtime for optimal performance
# ARM64 architecture for AWS Graviton/AgentCore

FROM --platform=linux/arm64 python:3.13-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    make \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir "aws-opentelemetry-distro>=0.10.1" boto3 && \
    pip install --no-cache-dir -r requirements.txt

# Runtime stage - minimal image
FROM --platform=linux/arm64 python:3.13-slim

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY . .

# Create session storage directory (AgentCore will mount EFS here)
RUN mkdir -p /mnt/session-data/checkpoints && \
    chmod -R 755 /mnt/session-data

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PORT=8080 \
    # Python thread pool settings for parallel execution
    PYTHONTHREADS=4

# OpenTelemetry Configuration
ENV OTEL_SERVICE_NAME=excelagent \
    OTEL_TRACES_EXPORTER=otlp \
    OTEL_METRICS_EXPORTER=otlp \
    OTEL_PYTHON_DISTRO=aws_distro \
    OTEL_PYTHON_CONFIGURATOR=aws_configurator \
    OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
    OTEL_TRACES_SAMPLER=always_on \
    OTEL_RESOURCE_ATTRIBUTES=service.name=agentic-mbr-langgraph \
    AGENT_OBSERVABILITY_ENABLED=true

# CloudWatch Integration (uncomment and configure as needed)
# ENV OTEL_EXPORTER_OTLP_LOGS_HEADERS=x-aws-log-group=agents/strands-agent-logs,x-aws-log-stream=default,x-aws-metric-namespace=agents

# Expose AG-UI port (required by AgentCore)
EXPOSE 8080             

# Run AG-UI server with uvicorn using OpenTelemetry instrumentation
# Single worker keeps request handling simple for AG-UI streaming and HITL
# Increased timeout for parallel execution (90s default -> 600s for complex queries)
CMD ["opentelemetry-instrument", "uvicorn", "agui_server_aws:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--log-level", "info", "--timeout-keep-alive", "600"]
                                                                   