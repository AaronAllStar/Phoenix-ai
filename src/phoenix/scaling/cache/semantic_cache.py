from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, Optional

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.infrastructure.db.models import SemanticCache
from phoenix.infrastructure.embeddings import get_embedding_engine

logger = structlog.get_logger()

class SemanticCacheService:
    def __init__(self, session: AsyncSession, threshold: float = 0.95):
        self.session = session
        self.threshold = threshold
        self.embedding_engine = get_embedding_engine()

    async def get(self, query_text: str) -> Optional[Dict[str, Any]]:
        """
        Check if a similar query exists in the cache.
        Using pgvector <-> operator for cosine distance.
        """
        query_embedding = await self.embedding_engine.encode_single(query_text)
        
        # 1 - (embedding <=> query_embedding) is cosine similarity
        # We use <-> for L2 distance or <=> for cosine distance in pgvector
        # For normalized embeddings, they are equivalent for ranking.
        stmt = (
            select(SemanticCache)
            .order_by(SemanticCache.embedding.cosine_distance(query_embedding))
            .limit(1)
        )
        
        result = await self.session.execute(stmt)
        cache_entry = result.scalar_one_or_none()
        
        if cache_entry:
            # Check similarity manually if needed or rely on a distance threshold
            # pgvector cosine_distance = 1 - cosine_similarity
            # So distance < (1 - threshold)
            distance = await self._get_distance(cache_entry.embedding, query_embedding)
            similarity = 1 - distance
            
            if similarity >= self.threshold:
                logger.info("cache.hit", query=query_text[:50], similarity=similarity)
                
                # Update hit count
                await self.session.execute(
                    update(SemanticCache)
                    .where(SemanticCache.id == cache_entry.id)
                    .values(hit_count=cache_entry.hit_count + 1, last_hit_at=datetime.utcnow())
                )
                await self.session.commit()
                
                return cache_entry.response_json
        
        logger.info("cache.miss", query=query_text[:50])
        return None

    async def set(self, query_text: str, response_json: Dict[str, Any]):
        """Store a new response in the semantic cache."""
        query_embedding = await self.embedding_engine.encode_single(query_text)
        
        new_entry = SemanticCache(
            query_text=query_text,
            response_json=response_json,
            embedding=query_embedding
        )
        
        self.session.add(new_entry)
        await self.session.commit()
        logger.debug("cache.stored", query=query_text[:50])

    async def _get_distance(self, emb1: Any, emb2: list[float]) -> float:
        # Simplified distance check for the service logic
        import numpy as np
        a = np.array(emb1)
        b = np.array(emb2)
        return 1 - np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
