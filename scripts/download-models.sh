#!/bin/sh
# =============================================================================
# Phoenix AaaS — Model Provisioning Script
# Downloads GGUF models and SentenceTransformers on first run
# =============================================================================
set -e

MODELS_DIR="/models"
HF_CACHE="/root/.cache/huggingface"

echo "============================================"
echo "Phoenix AaaS — Model Provisioner"
echo "============================================"

mkdir -p "$MODELS_DIR"
mkdir -p "$HF_CACHE"

# ---------------------------------------------------------------------------
# GGUF Models (llama-cpp-python)
# ---------------------------------------------------------------------------

download_gguf() {
    local url="$1"
    local filename="$2"
    local filepath="$MODELS_DIR/$filename"

    if [ -f "$filepath" ]; then
        echo "[SKIP] $filename already exists"
    else
        echo "[DOWNLOAD] $filename..."
        curl -L -o "$filepath" "$url" --progress-bar
        echo "[DONE] $filename downloaded ($(du -h "$filepath" | cut -f1))"
    fi
}

# Dev model: small, fast, CPU-friendly (~4.4GB)
download_gguf \
    "https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf" \
    "mistral-7b-instruct-Q4_K_M.gguf"

# Production model: larger, higher quality (~4.9GB)
# Uncomment for prod provisioning:
# download_gguf \
#     "https://huggingface.co/TheBloke/Llama-3-8B-Instruct-GGUF/resolve/main/llama-3-8b-instruct.Q4_K_M.gguf" \
#     "llama-3-8b-Q4_K_M.gguf"

# Large model for production GPU (~40GB):
# download_gguf \
#     "https://huggingface.co/TheBloke/Llama-3-70B-Instruct-GGUF/resolve/main/llama-3-70b-instruct.Q4_K_M.gguf" \
#     "llama-3-70b-Q4_K_M.gguf"

# ---------------------------------------------------------------------------
# SentenceTransformers models
# ---------------------------------------------------------------------------

echo ""
echo "[INFO] SentenceTransformers models will be downloaded on first use"
echo "[INFO] Cached in: $HF_CACHE"
echo ""

# Pre-download the embedding model using Python
if command -v python3 >/dev/null 2>&1 || command -v python >/dev/null 2>&1; then
    PYTHON_CMD=$(command -v python3 || command -v python)
    echo "[DOWNLOAD] Pre-downloading all-MiniLM-L6-v2..."
    $PYTHON_CMD -c "
try:
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer('all-MiniLM-L6-v2')
    print('[DONE] all-MiniLM-L6-v2 ready')
except Exception as e:
    print(f'[WARN] Could not pre-download: {e}')
    print('[INFO] Will download on first use')
" 2>/dev/null || echo "[WARN] Python not available for pre-download"
fi

# ---------------------------------------------------------------------------
# Skills / Expert profiles (pre-trained embeddings)
# ---------------------------------------------------------------------------

echo ""
echo "[INFO] Expert profiles will be generated on first startup"
echo ""

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

echo "============================================"
echo "Model Provisioning Complete"
echo "============================================"
echo ""
echo "Models directory:"
ls -lh "$MODELS_DIR" 2>/dev/null || echo "  (empty — models will download on startup)"
echo ""
echo "HuggingFace cache:"
ls -lh "$HF_CACHE" 2>/dev/null || echo "  (empty — will populate on first use)"
echo ""
