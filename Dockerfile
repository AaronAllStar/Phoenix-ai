# ============================================================================
# Phoenix AaaS — Multi-Stage Dockerfile
# Supports: CPU (dev), GPU/CUDA (prod), NPU (future)
# ============================================================================

# ---------------------------------------------------------------------------
# Stage 1: Base Python + system deps
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS base

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    libpq-dev \
    curl \
    git \
    wget \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ---------------------------------------------------------------------------
# Stage 2a: CPU build — llama-cpp-python without GPU
# ---------------------------------------------------------------------------
FROM base AS build-cpu

RUN CMAKE_ARGS="-DLLAMA_NATIVE=OFF" \
    FORCE_CMAKE=1 \
    pip install --no-cache-dir llama-cpp-python

# ---------------------------------------------------------------------------
# Stage 2b: CUDA build — llama-cpp-python with GPU offload
# ---------------------------------------------------------------------------
FROM nvidia/cuda:12.4.1-devel-ubuntu22.04 AS build-cuda

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 python3.11-venv python3-pip \
    build-essential cmake \
    libpq-dev \
    git \
    && rm -rf /var/lib/apt/lists/*

RUN python3.11 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN CMAKE_ARGS="-DGGML_CUDA=ON -DLLAMA_NATIVE=ON" \
    FORCE_CMAKE=1 \
    pip install --no-cache-dir llama-cpp-python

# ---------------------------------------------------------------------------
# Stage 3: Python dependencies (shared)
# ---------------------------------------------------------------------------
FROM base AS deps

COPY pyproject.toml .

RUN pip install --no-cache-dir .

# For dev/test, also install dev dependencies
FROM deps AS deps-dev

RUN pip install --no-cache-dir ".[dev]"

# ---------------------------------------------------------------------------
# Stage 4: Application image — CPU (dev/test)
# ---------------------------------------------------------------------------
FROM deps-dev AS app-cpu

COPY --from=build-cpu /usr/local/lib/python3.11/site-packages/llama_cpp/ \
    /usr/local/lib/python3.11/site-packages/llama_cpp/
COPY --from=build-cpu /usr/local/lib/python3.11/site-packages/llama_cpp_python*.dist-info/ \
    /usr/local/lib/python3.11/site-packages/llama_cpp_python*.dist-info/

COPY src/ src/
COPY scripts/ scripts/
COPY alembic/ alembic/
COPY alembic.ini .

RUN chmod +x scripts/*.sh

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/v1/health || exit 1

CMD ["uvicorn", "phoenix.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]

# ---------------------------------------------------------------------------
# Stage 5: Application image — GPU (production)
# ---------------------------------------------------------------------------
FROM deps AS app-gpu

COPY --from=build-cuda /opt/venv/lib/python3.11/site-packages/llama_cpp/ \
    /usr/local/lib/python3.11/site-packages/llama_cpp/
COPY --from=build-cuda /opt/venv/lib/python3.11/site-packages/llama_cpp_python*.dist-info/ \
    /usr/local/lib/python3.11/site-packages/llama_cpp_python*.dist-info/

COPY src/ src/
COPY scripts/ scripts/
COPY alembic/ alembic/
COPY alembic.ini .

RUN chmod +x scripts/*.sh

ENV NVIDIA_VISIBLE_DEVICES=all \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=90s --retries=5 \
    CMD curl -f http://localhost:8000/v1/health || exit 1

CMD ["uvicorn", "phoenix.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]

# ---------------------------------------------------------------------------
# Stage 6: Test image (mocked LLM, no model download needed)
# ---------------------------------------------------------------------------
FROM deps-dev AS app-test

COPY src/ src/
COPY scripts/ scripts/
COPY tests/ tests/
COPY alembic/ alembic/
COPY alembic.ini .

RUN chmod +x scripts/*.sh

ENV APP_ENV=test \
    LLM_USE_MOCK=1 \
    EMBEDDING_USE_MOCK=1

EXPOSE 8000

CMD ["uvicorn", "phoenix.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ---------------------------------------------------------------------------
# Default target: CPU dev
# ---------------------------------------------------------------------------
FROM app-cpu AS runtime
