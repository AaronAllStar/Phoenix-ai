"""
Phoenix AaaS — Immutable Audit Log
Records every agent decision with full provenance chain.
Tamper-evident via hash chaining.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger()


@dataclass
class AuditEntry:
    entry_id: str
    timestamp: float
    tenant_id: str
    request_id: str
    event_type: str
    actor: str
    action: str
    resource: str
    details: dict[str, Any]
    previous_hash: str
    entry_hash: str = ""

    def compute_hash(self) -> str:
        content = json.dumps({
            "entry_id": self.entry_id,
            "timestamp": self.timestamp,
            "tenant_id": self.tenant_id,
            "request_id": self.request_id,
            "event_type": self.event_type,
            "actor": self.actor,
            "action": self.action,
            "resource": self.resource,
            "details": self.details,
            "previous_hash": self.previous_hash,
        }, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()


@dataclass
class DecisionProvenance:
    request_id: str
    tenant_id: str
    signal: str
    routing_decision: dict[str, Any]
    expert_contributions: list[dict[str, Any]]
    aggregation_result: dict[str, Any]
    guardrail_verdicts: list[dict[str, Any]]
    final_response: str
    timestamp: float = field(default_factory=time.time)

    def to_audit_details(self) -> dict[str, Any]:
        return {
            "signal_summary": self.signal[:200],
            "routing": {
                "selected": self.routing_decision.get("selected_experts", []),
                "scores": self.routing_decision.get("scores", {}),
                "reasoning": self.routing_decision.get("reasoning", ""),
            },
            "expert_contributions": [
                {
                    "expert": c.get("expert_name"),
                    "confidence": c.get("confidence"),
                    "weight": c.get("weight"),
                    "latency_ms": c.get("latency_ms"),
                    "output_summary": c.get("content", "")[:200],
                }
                for c in self.expert_contributions
            ],
            "aggregation": {
                "strategy": self.aggregation_result.get("strategy"),
                "weights": self.aggregation_result.get("weights", {}),
            },
            "guardrails": [
                {"check": v.get("check_name"), "passed": v.get("passed"), "reason": v.get("reason")}
                for v in self.guardrail_verdicts
            ],
            "response_summary": self.final_response[:200],
        }


class ImmutableAuditLog:
    def __init__(self) -> None:
        self._chain: list[AuditEntry] = []
        self._index: dict[str, list[str]] = {}

    def append(
        self,
        tenant_id: str,
        request_id: str,
        event_type: str,
        actor: str,
        action: str,
        resource: str,
        details: dict[str, Any],
    ) -> AuditEntry:
        previous_hash = self._chain[-1].entry_hash if self._chain else "GENESIS"

        entry = AuditEntry(
            entry_id=str(uuid.uuid4()),
            timestamp=time.time(),
            tenant_id=tenant_id,
            request_id=request_id,
            event_type=event_type,
            actor=actor,
            action=action,
            resource=resource,
            details=details,
            previous_hash=previous_hash,
        )
        entry.entry_hash = entry.compute_hash()
        self._chain.append(entry)

        idx_key = f"{tenant_id}:{request_id}"
        if idx_key not in self._index:
            self._index[idx_key] = []
        self._index[idx_key].append(entry.entry_id)

        logger.info(
            "audit.appended",
            entry_id=entry.entry_id[:8],
            event_type=event_type,
            actor=actor,
            action=action,
        )

        return entry

    def log_decision(self, provenance: DecisionProvenance) -> AuditEntry:
        return self.append(
            tenant_id=provenance.tenant_id,
            request_id=provenance.request_id,
            event_type="agent_decision",
            actor="moe_router",
            action="composite_decision",
            resource=f"request:{provenance.request_id}",
            details=provenance.to_audit_details(),
        )

    def log_guardrail_event(
        self, tenant_id: str, request_id: str, check: str, passed: bool, reason: str
    ) -> AuditEntry:
        return self.append(
            tenant_id=tenant_id,
            request_id=request_id,
            event_type="guardrail_check",
            actor="guardrails",
            action=f"check_{check}",
            resource=f"guardrail:{check}",
            details={"passed": passed, "reason": reason},
        )

    def log_access(
        self, tenant_id: str, user_id: str, action: str, resource: str
    ) -> AuditEntry:
        return self.append(
            tenant_id=tenant_id,
            request_id="N/A",
            event_type="access",
            actor=user_id,
            action=action,
            resource=resource,
            details={},
        )

    def verify_chain(self) -> tuple[bool, int]:
        for i, entry in enumerate(self._chain):
            if entry.entry_hash != entry.compute_hash():
                return False, i
            if i > 0 and entry.previous_hash != self._chain[i - 1].entry_hash:
                return False, i
        return True, len(self._chain)

    def get_by_request(self, request_id: str) -> list[AuditEntry]:
        return [e for e in self._chain if e.request_id == request_id]

    def get_by_tenant(self, tenant_id: str, limit: int = 100) -> list[AuditEntry]:
        return [e for e in self._chain if e.tenant_id == tenant_id][-limit:]

    @property
    def chain_length(self) -> int:
        return len(self._chain)


_audit_log: ImmutableAuditLog | None = None


def get_audit_log() -> ImmutableAuditLog:
    global _audit_log
    if _audit_log is None:
        _audit_log = ImmutableAuditLog()
    return _audit_log
