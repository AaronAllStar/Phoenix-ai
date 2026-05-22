from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, List, Optional

import structlog

from phoenix.domain.schemas import ExecutionStep, MemoryEntry
from phoenix.infrastructure.db.uow import UnitOfWork
from phoenix.infrastructure.embeddings import get_embedding_engine

logger = structlog.get_logger()


class SessionMemory:
    def __init__(self) -> None:
        self._sessions: Dict[str, List[Dict[str, Any]]] = {}

    def add(self, session_id: str, role: str, content: str, metadata: Optional[Dict] = None) -> None:
        if session_id not in self._sessions:
            self._sessions[session_id] = []
        self._sessions[session_id].append({
            "role": role,
            "content": content,
            "metadata": metadata or {},
        })
        if len(self._sessions[session_id]) > 100:
            self._sessions[session_id] = self._sessions[session_id][-100:]

    def get_context(self, session_id: str, limit: int = 10) -> List[Dict[str, str]]:
        entries = self._sessions.get(session_id, [])
        return entries[-limit:]

    def clear(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)


class MemoryManager:
    def __init__(self) -> None:
        self.session = SessionMemory()

    async def recall(
        self,
        tenant_id: str,
        query: str,
        session_id: Optional[str] = None,
        limit: int = 5,
    ) -> tuple[List[Dict[str, Any]], ExecutionStep]:
        t0 = time.time()
        embedder = get_embedding_engine()
        query_embedding = await embedder.encode_single(query)

        results: List[Dict[str, Any]] = []

        if session_id:
            session_ctx = self.session.get_context(session_id, limit=5)
            for entry in session_ctx:
                results.append({
                    "source": "session",
                    "content": entry["content"],
                    "role": entry["role"],
                    "similarity": 1.0,
                })

        try:
            async with UnitOfWork(tenant_id) as uow:
                similar = await uow.episodic_memory.search_similar(query_embedding, limit=limit)
                for entry in similar:
                    results.append({
                        "source": "episodic",
                        "content": entry["content"],
                        "role": entry.get("role", "unknown"),
                        "similarity": entry.get("similarity", 0),
                        "expert_used": entry.get("expert_used"),
                    })

                semantic = await uow.semantic_memory.search_similar(query_embedding, limit=3)
                for entry in semantic:
                    results.append({
                        "source": "semantic",
                        "content": entry["content"],
                        "doc_type": entry.get("doc_type", "unknown"),
                        "title": entry.get("title", ""),
                        "similarity": entry.get("similarity", 0),
                    })
        except Exception as e:
            logger.warning("memory.recall_failed", error=str(e))

        results.sort(key=lambda x: x.get("similarity", 0), reverse=True)
        results = results[:limit]

        step = ExecutionStep(
            node_name="memory",
            action="recall",
            input_summary=f"query='{query[:60]}...', tenant={tenant_id}",
            output_summary=f"recalled={len(results)} memories",
            duration_ms=(time.time() - t0) * 1000,
        )

        return results, step

    async def store_interaction(
        self,
        tenant_id: str,
        session_id: str,
        request_message: str,
        response: str,
        expert_used: Optional[str] = None,
    ) -> None:
        embedder = get_embedding_engine()

        self.session.add(session_id, "user", request_message)
        self.session.add(session_id, "assistant", response, {"expert": expert_used})

        try:
            user_emb = await embedder.encode_single(request_message)
            assistant_emb = await embedder.encode_single(response)

            async with UnitOfWork(tenant_id) as uow:
                await uow.episodic_memory.add(
                    session_id=session_id,
                    role="user",
                    content=request_message,
                    embedding=user_emb,
                )
                await uow.episodic_memory.add(
                    session_id=session_id,
                    role="assistant",
                    content=response,
                    expert_used=expert_used,
                    embedding=assistant_emb,
                )
                await uow.commit()
        except Exception as e:
            logger.warning("memory.store_failed", error=str(e))


_memory: MemoryManager | None = None


def get_memory_manager() -> MemoryManager:
    global _memory
    if _memory is None:
        _memory = MemoryManager()
    return _memory
