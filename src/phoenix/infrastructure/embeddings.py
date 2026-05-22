from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import List

import numpy as np
import structlog

from phoenix.config import get_settings

logger = structlog.get_logger()

_executor = ThreadPoolExecutor(max_workers=2)


class EmbeddingEngine:
    def __init__(self) -> None:
        settings = get_settings()
        self._model_name = settings.embedding.model_name
        self._device = settings.embedding.device
        self._dimension = settings.embedding.dimension
        self._model = None
        self._loaded = False

    def _load_model(self) -> None:
        if self._loaded:
            return
        try:
            from sentence_transformers import SentenceTransformer

            logger.info("embeddings.loading_model", model=self._model_name)
            self._model = SentenceTransformer(self._model_name, device=self._device)
            self._loaded = True
            logger.info("embeddings.model_loaded", model=self._model_name)
        except Exception as e:
            logger.error("embeddings.load_failed", error=str(e))
            raise

    def _encode_sync(self, texts: List[str]) -> np.ndarray:
        self._load_model()
        return self._model.encode(texts, normalize_embeddings=True)

    async def encode(self, texts: List[str]) -> np.ndarray:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(_executor, lambda: self._encode_sync(texts))

    async def encode_single(self, text: str) -> List[float]:
        result = await self.encode([text])
        return result[0].tolist()

    async def encode_batch(self, texts: List[str], batch_size: int = 32) -> List[List[float]]:
        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            embeddings = await self.encode(batch)
            all_embeddings.extend(embeddings.tolist())
        return all_embeddings

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def is_loaded(self) -> bool:
        return self._loaded


_embedding_engine: EmbeddingEngine | None = None


def get_embedding_engine() -> EmbeddingEngine:
    global _embedding_engine
    if _embedding_engine is None:
        _embedding_engine = EmbeddingEngine()
    return _embedding_engine
