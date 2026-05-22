from __future__ import annotations

import contextvars
from dataclasses import dataclass, field
from typing import Any

from phoenix.domain.schemas import TenantConfig


@dataclass
class RequestContext:
    tenant_id: str
    session_id: str
    request_id: str
    tenant_config: TenantConfig | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


_current_context: contextvars.ContextVar[RequestContext | None] = contextvars.ContextVar(
    "current_request_context", default=None
)


def set_request_context(ctx: RequestContext) -> contextvars.Token:
    return _current_context.set(ctx)


def get_request_context() -> RequestContext:
    ctx = _current_context.get()
    if ctx is None:
        raise RuntimeError("No request context set. Ensure tenant middleware is active.")
    return ctx


def get_tenant_id() -> str:
    return get_request_context().tenant_id


def get_request_id() -> str:
    return get_request_context().request_id


def reset_request_context(token: contextvars.Token) -> None:
    _current_context.reset(token)
