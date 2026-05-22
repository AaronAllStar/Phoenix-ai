from __future__ import annotations

import time
from typing import Any, Dict

import jwt
import structlog
from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from phoenix.config import get_settings
from phoenix.multitenancy.context import RequestContext, get_request_context

logger = structlog.get_logger()
security = HTTPBearer()


def create_jwt_token(tenant_id: str, roles: list[str] | None = None) -> str:
    settings = get_settings()
    payload = {
        "tenant_id": tenant_id,
        "roles": roles or ["user"],
        "iat": int(time.time()),
    }
    return jwt.encode(payload, settings.auth.secret_key, algorithm=settings.auth.algorithm)


def decode_jwt_token(token: str) -> Dict[str, Any]:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.auth.secret_key, algorithms=[settings.auth.algorithm])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


async def get_current_tenant(
    credentials: HTTPAuthorizationCredentials = Security(security),
) -> str:
    payload = decode_jwt_token(credentials.credentials)
    tenant_id = payload.get("tenant_id")
    if not tenant_id:
        raise HTTPException(status_code=401, detail="No tenant_id in token")
    return tenant_id
