from __future__ import annotations

from types import TracebackType

from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.infrastructure.db.repositories import (
    AuditLogRepository,
    EpisodicMemoryRepository,
    SemanticMemoryRepository,
    SessionStateRepository,
    EvaluationRepository,
)
from phoenix.infrastructure.db.session import get_session_factory


class UnitOfWork:
    def __init__(self, tenant_id: str) -> None:
        self.tenant_id = tenant_id
        self._session: AsyncSession | None = None
        self.episodic_memory: EpisodicMemoryRepository
        self.semantic_memory: SemanticMemoryRepository
        self.session_state: SessionStateRepository
        self.audit_log: AuditLogRepository
        self.evaluation: EvaluationRepository

    async def __aenter__(self) -> UnitOfWork:
        factory = get_session_factory()
        self._session = factory()
        self.episodic_memory = EpisodicMemoryRepository(self._session, self.tenant_id)
        self.semantic_memory = SemanticMemoryRepository(self._session, self.tenant_id)
        self.session_state = SessionStateRepository(self._session, self.tenant_id)
        self.audit_log = AuditLogRepository(self._session, self.tenant_id)
        self.evaluation = EvaluationRepository(self._session, self.tenant_id)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._session is None:
            return
        try:
            if exc_type is None:
                await self._session.commit()
            else:
                await self._session.rollback()
        finally:
            await self._session.close()

    async def commit(self) -> None:
        if self._session:
            await self._session.commit()

    async def rollback(self) -> None:
        if self._session:
            await self._session.rollback()
