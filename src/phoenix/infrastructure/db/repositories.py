from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.infrastructure.db.models import (
    TenantAuditLog,
    TenantEpisodicMemory,
    TenantSemanticMemory,
    TenantSessionState,
    TenantEvaluation,
)


class BaseRepository(ABC):
    def __init__(self, session: AsyncSession, tenant_id: str) -> None:
        self.session = session
        self.tenant_id = tenant_id
        self._schema = f"tenant_{tenant_id.replace('-', '_')}"

    async def _set_schema(self) -> None:
        await self.session.execute(text(f"SET search_path TO {self._schema}, public"))


class EpisodicMemoryRepository(BaseRepository):
    async def add(
        self,
        session_id: str,
        role: str,
        content: str,
        expert_used: Optional[str] = None,
        embedding: Optional[List[float]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TenantEpisodicMemory:
        await self._set_schema()
        entry = TenantEpisodicMemory(
            session_id=session_id,
            role=role,
            content=content,
            expert_used=expert_used,
            embedding=embedding,
            metadata_=metadata or {},
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def search_similar(
        self, query_embedding: List[float], limit: int = 5
    ) -> List[Dict[str, Any]]:
        await self._set_schema()
        embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
        stmt = text(
            """
            SELECT id, session_id, role, content, expert_used, metadata,
                   1 - (embedding <=> :embedding::vector) AS similarity
            FROM episodic_memory
            WHERE embedding IS NOT NULL
            ORDER BY embedding <=> :embedding::vector
            LIMIT :limit
            """
        )
        result = await self.session.execute(
            stmt, {"embedding": embedding_str, "limit": limit}
        )
        rows = result.fetchall()
        return [
            {
                "id": str(row.id),
                "session_id": row.session_id,
                "role": row.role,
                "content": row.content,
                "expert_used": row.expert_used,
                "metadata": row.metadata,
                "similarity": float(row.similarity),
            }
            for row in rows
        ]

    async def get_by_session(
        self, session_id: str, limit: int = 50
    ) -> List[TenantEpisodicMemory]:
        await self._set_schema()
        stmt = (
            select(TenantEpisodicMemory)
            .where(TenantEpisodicMemory.session_id == session_id)
            .order_by(TenantEpisodicMemory.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class SemanticMemoryRepository(BaseRepository):
    async def add(
        self,
        doc_type: str,
        title: str,
        content: str,
        embedding: Optional[List[float]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TenantSemanticMemory:
        await self._set_schema()
        entry = TenantSemanticMemory(
            doc_type=doc_type,
            title=title,
            content=content,
            embedding=embedding,
            metadata_=metadata or {},
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def search_similar(
        self, query_embedding: List[float], limit: int = 5
    ) -> List[Dict[str, Any]]:
        await self._set_schema()
        embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
        stmt = text(
            """
            SELECT id, doc_type, title, content, metadata,
                   1 - (embedding <=> :embedding::vector) AS similarity
            FROM semantic_memory
            WHERE embedding IS NOT NULL
            ORDER BY embedding <=> :embedding::vector
            LIMIT :limit
            """
        )
        result = await self.session.execute(
            stmt, {"embedding": embedding_str, "limit": limit}
        )
        rows = result.fetchall()
        return [
            {
                "id": str(row.id),
                "doc_type": row.doc_type,
                "title": row.title,
                "content": row.content,
                "metadata": row.metadata,
                "similarity": float(row.similarity),
            }
            for row in rows
        ]


class SessionStateRepository(BaseRepository):
    async def get(self, session_id: str) -> Optional[TenantSessionState]:
        await self._set_schema()
        stmt = select(TenantSessionState).where(
            TenantSessionState.session_id == session_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert(
        self, session_id: str, state_json: Dict[str, Any]
    ) -> TenantSessionState:
        await self._set_schema()
        existing = await self.get(session_id)
        if existing:
            existing.state_json = state_json
            await self.session.flush()
            return existing
        entry = TenantSessionState(session_id=session_id, state_json=state_json)
        self.session.add(entry)
        await self.session.flush()
        return entry


class AuditLogRepository(BaseRepository):
    async def add(
        self,
        request_id: str,
        event_type: str,
        payload: Dict[str, Any],
        expert_name: Optional[str] = None,
        latency_ms: Optional[float] = None,
    ) -> TenantAuditLog:
        await self._set_schema()
        entry = TenantAuditLog(
            request_id=request_id,
            event_type=event_type,
            expert_name=expert_name,
            payload=payload,
            latency_ms=latency_ms,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def get_by_request(self, request_id: str) -> List[TenantAuditLog]:
        await self._set_schema()
        stmt = (
            select(TenantAuditLog)
            .where(TenantAuditLog.request_id == request_id)
            .order_by(TenantAuditLog.created_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class EvaluationRepository(BaseRepository):
    async def add(
        self,
        request_id: str,
        session_id: str,
        response_content: str,
        relevance_score: float,
        groundedness_score: float,
        actionability_score: float,
        reasoning: Optional[str] = None,
    ) -> TenantEvaluation:
        await self._set_schema()
        entry = TenantEvaluation(
            request_id=request_id,
            session_id=session_id,
            response_content=response_content,
            relevance_score=relevance_score,
            groundedness_score=groundedness_score,
            actionability_score=actionability_score,
            reasoning=reasoning,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry
