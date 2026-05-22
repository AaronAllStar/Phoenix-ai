"""
Phoenix AaaS — Zero-Trust Inter-Agent Communication
Every message is signed with ephemeral tokens and verified before processing.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger()

MASTER_KEY = os.environ.get("PHOENIX_MASTER_KEY", "dev-master-key-change-in-production")


@dataclass
class SignedMessage:
    message_id: str
    source: str
    target: str
    payload: dict[str, Any]
    timestamp: float
    tenant_id: str
    signature: str
    ephemeral_token: str
    ttl_seconds: int = 30

    def is_expired(self) -> bool:
        return time.time() - self.timestamp > self.ttl_seconds

    def to_dict(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "source": self.source,
            "target": self.target,
            "payload": self.payload,
            "timestamp": self.timestamp,
            "tenant_id": self.tenant_id,
            "signature": self.signature,
            "ephemeral_token": self.ephemeral_token,
            "ttl_seconds": self.ttl_seconds,
        }


class ZeroTrustBus:
    def __init__(self, master_key: str = MASTER_KEY) -> None:
        self._master_key = master_key.encode()
        self._ephemeral_tokens: dict[str, float] = {}
        self._used_nonces: set[str] = set()
        self._token_ttl = 300

    def _derive_tenant_key(self, tenant_id: str) -> bytes:
        return hmac.new(
            self._master_key, tenant_id.encode(), hashlib.sha256
        ).digest()

    def _generate_ephemeral_token(self, tenant_id: str, agent_id: str) -> str:
        nonce = uuid.uuid4().hex
        payload = f"{tenant_id}:{agent_id}:{time.time()}:{nonce}"
        token = hmac.new(
            self._derive_tenant_key(tenant_id), payload.encode(), hashlib.sha256
        ).hexdigest()
        self._ephemeral_tokens[token] = time.time()
        self._cleanup_expired_tokens()
        return token

    def _verify_ephemeral_token(self, token: str, tenant_id: str) -> bool:
        if token not in self._ephemeral_tokens:
            return False
        issued_at = self._ephemeral_tokens[token]
        if time.time() - issued_at > self._token_ttl:
            del self._ephemeral_tokens[token]
            return False
        return True

    def _sign(self, tenant_id: str, content: str) -> str:
        key = self._derive_tenant_key(tenant_id)
        return hmac.new(key, content.encode(), hashlib.sha256).hexdigest()

    def _verify_signature(self, tenant_id: str, content: str, signature: str) -> bool:
        expected = self._sign(tenant_id, content)
        return hmac.compare_digest(expected, signature)

    def sign_message(
        self, source: str, target: str, payload: dict[str, Any], tenant_id: str
    ) -> SignedMessage:
        message_id = str(uuid.uuid4())
        timestamp = time.time()
        ephemeral_token = self._generate_ephemeral_token(tenant_id, source)

        content = json.dumps({
            "message_id": message_id,
            "source": source,
            "target": target,
            "payload": payload,
            "timestamp": timestamp,
            "tenant_id": tenant_id,
        }, sort_keys=True)

        signature = self._sign(tenant_id, content)

        return SignedMessage(
            message_id=message_id,
            source=source,
            target=target,
            payload=payload,
            timestamp=timestamp,
            tenant_id=tenant_id,
            signature=signature,
            ephemeral_token=ephemeral_token,
        )

    def verify_message(self, message: SignedMessage) -> tuple[bool, str]:
        if message.is_expired():
            return False, "Message expired"

        if not self._verify_ephemeral_token(message.ephemeral_token, message.tenant_id):
            return False, "Invalid or expired ephemeral token"

        content = json.dumps({
            "message_id": message.message_id,
            "source": message.source,
            "target": message.target,
            "payload": message.payload,
            "timestamp": message.timestamp,
            "tenant_id": message.tenant_id,
        }, sort_keys=True)

        if not self._verify_signature(message.tenant_id, content, message.signature):
            return False, "Invalid signature"

        return True, "OK"

    def _cleanup_expired_tokens(self) -> None:
        now = time.time()
        expired = [t for t, ts in self._ephemeral_tokens.items() if now - ts > self._token_ttl]
        for t in expired:
            del self._ephemeral_tokens[t]


_zero_trust: ZeroTrustBus | None = None


def get_zero_trust_bus() -> ZeroTrustBus:
    global _zero_trust
    if _zero_trust is None:
        _zero_trust = ZeroTrustBus()
    return _zero_trust
