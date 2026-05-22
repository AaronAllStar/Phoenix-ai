from __future__ import annotations

from typing import Any, Dict, List

from phoenix.cqrs.base import (
    GetAuditLogQuery,
    GetTenantConfigQuery,
    QueryHandler,
    RecallMemoryQuery,
)
from phoenix.domain.schemas import MemoryEntry, TenantConfig
from phoenix.infrastructure.db.uow import UnitOfWork
from phoenix.memory.manager import get_memory_manager


class RecallMemoryHandler(QueryHandler[List[Dict[str, Any]]]):
    async def handle(self, query: RecallMemoryQuery) -> List[Dict[str, Any]]:
        memory = get_memory_manager()
        results, _ = await memory.recall(
            tenant_id=query.tenant_id,
            query=query.query,
            session_id=query.session_id,
            limit=query.limit,
        )
        return results


class GetAuditLogHandler(QueryHandler[List[Dict[str, Any]]]):
    async def handle(self, query: GetAuditLogQuery) -> List[Dict[str, Any]]:
        async with UnitOfWork(query.tenant_id) as uow:
            entries = await uow.audit_log.get_by_request(query.request_id)
            return [
                {
                    "id": str(e.id),
                    "request_id": e.request_id,
                    "event_type": e.event_type,
                    "expert_name": e.expert_name,
                    "payload": e.payload,
                    "latency_ms": e.latency_ms,
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in entries
            ]


class GetTenantConfigHandler(QueryHandler[TenantConfig]):
    async def handle(self, query: GetTenantConfigQuery) -> TenantConfig:
        return TenantConfig(tenant_id=query.tenant_id)
