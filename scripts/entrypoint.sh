#!/bin/bash
# =============================================================================
# Phoenix AaaS — Entrypoint Script
# Handles initialization, migrations, and model provisioning
# =============================================================================
set -e

echo "============================================"
echo "Phoenix AaaS — Starting"
echo "============================================"
echo "  Environment: ${APP_ENV:-development}"
echo "  LLM Mock:    ${LLM_USE_MOCK:-0}"
echo "  Embed Mock:  ${EMBEDDING_USE_MOCK:-0}"
echo "============================================"

# ---------------------------------------------------------------------------
# Wait for dependencies
# ---------------------------------------------------------------------------

echo ""
echo "[1/4] Waiting for dependencies..."

# Wait for PostgreSQL
until pg_isready -h "${DATABASE_HOST:-postgres}" -p "${DATABASE_PORT:-5432}" -U phoenix 2>/dev/null; do
    echo "  Waiting for PostgreSQL..."
    sleep 2
done
echo "  PostgreSQL: ready"

# Wait for Redis
until redis-cli -h "${REDIS_HOST:-redis}" -p "${REDIS_PORT:-6379}" ping 2>/dev/null; do
    echo "  Waiting for Redis..."
    sleep 2
done
echo "  Redis: ready"

# ---------------------------------------------------------------------------
# Run database migrations
# ---------------------------------------------------------------------------

echo ""
echo "[2/4] Running database migrations..."

if [ -f "alembic.ini" ]; then
    alembic upgrade head 2>/dev/null || echo "  (No migrations to run)"
else
    echo "  (No alembic.ini found, skipping)"
fi

# ---------------------------------------------------------------------------
# Download models if needed
# ---------------------------------------------------------------------------

echo ""
echo "[3/4] Checking models..."

if [ "${LLM_USE_MOCK:-0}" = "1" ]; then
    echo "  LLM: MOCK mode (no model needed)"
elif [ -f "${LLM_MODEL_PATH}" ]; then
    echo "  LLM: Model found at ${LLM_MODEL_PATH}"
else
    echo "  LLM: Model not found at ${LLM_MODEL_PATH}"
    echo "  Downloading..."
    /app/scripts/download-models.sh
fi

if [ "${EMBEDDING_USE_MOCK:-0}" = "1" ]; then
    echo "  Embeddings: MOCK mode"
else
    echo "  Embeddings: Will download on first use"
fi

# ---------------------------------------------------------------------------
# Start application
# ---------------------------------------------------------------------------

echo ""
echo "[4/4] Starting Phoenix API..."
echo ""

exec "$@"
