from __future__ import annotations

import abc
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

TResult = TypeVar("TResult")


class Command(abc.ABC):
    pass


class Query(abc.ABC):
    pass


@dataclass
class ProcessAgentChatCommand(Command):
    tenant_id: str
    session_id: str
    request_id: str
    message: str
    context: dict
    max_experts: int = 2
    temperature: float | None = None
    force_expert: str | None = None


@dataclass
class StoreMemoryCommand(Command):
    tenant_id: str
    session_id: str
    message: str
    response: str
    expert_used: str | None = None


@dataclass
class RecallMemoryQuery(Query):
    tenant_id: str
    query: str
    session_id: str | None = None
    limit: int = 5


@dataclass
class GetAuditLogQuery(Query):
    tenant_id: str
    request_id: str


@dataclass
class GetTenantConfigQuery(Query):
    tenant_id: str


class CommandHandler(abc.ABC, Generic[TResult]):
    @abc.abstractmethod
    async def handle(self, command: Command) -> TResult: ...


class QueryHandler(abc.ABC, Generic[TResult]):
    @abc.abstractmethod
    async def handle(self, query: Query) -> TResult: ...
