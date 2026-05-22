from __future__ import annotations

import time
from typing import Any, Dict, Optional
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from pydantic import BaseModel

from phoenix.cqrs.base import ProcessAgentChatCommand, RecallMemoryQuery, GetAuditLogQuery
from phoenix.cqrs.commands.chat_handler import get_chat_handler
from phoenix.cqrs.queries.handlers import (
    GetAuditLogHandler,
    GetTenantConfigHandler,
    RecallMemoryHandler,
)
from phoenix.dashboard.ws_handler import get_dashboard_manager
from phoenix.domain.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    TenantConfig,
)
from phoenix.experts.registry import EXPERT_REGISTRY
from phoenix.gateway.auth import get_current_tenant
from phoenix.infrastructure.redis.metrics import get_metrics
from phoenix.multitenancy.context import RequestContext, set_request_context

logger = structlog.get_logger()

router = APIRouter(prefix="/v1", tags=["Agent API"])

chat_handler = get_chat_handler()
recall_handler = RecallMemoryHandler()
audit_handler = GetAuditLogHandler()
config_handler = GetTenantConfigHandler()


@router.post(
    "/agents/chat",
    response_model=AgentChatResponse,
    summary="Process agent chat request",
    description="Sends a signal to the multi-agent system. The MoE router selects the best experts and returns a composed response.",
)
async def agent_chat(
    request: AgentChatRequest,
    tenant_id: str = Depends(get_current_tenant),
) -> AgentChatResponse:
    request_id = str(uuid4())
    session_id = request.session_id or str(uuid4())

    ctx = RequestContext(
        tenant_id=tenant_id,
        session_id=session_id,
        request_id=request_id,
    )
    token = set_request_context(ctx)

    try:
        command = ProcessAgentChatCommand(
            tenant_id=tenant_id,
            session_id=session_id,
            request_id=request_id,
            message=request.message,
            context=request.context,
            max_experts=request.max_experts,
            temperature=request.temperature,
            force_expert=request.force_expert,
        )

        response = await chat_handler.handle(command)

        dashboard = get_dashboard_manager()
        await dashboard.broadcast_routing_decision(
            selected=response.experts_selected,
            scores=response.expert_scores,
            tenant_id=tenant_id,
            request_id=request_id,
        )

        metrics = get_metrics()
        await metrics.record_routing_decision(
            selected=response.experts_selected,
            scores=response.expert_scores,
            tenant_id=tenant_id,
        )

        return response
    finally:
        from phoenix.multitenancy.context import reset_request_context
        reset_request_context(token)


@router.get(
    "/agents",
    summary="List available experts",
    description="Returns all registered expert agents and their capabilities.",
)
async def list_agents(
    tenant_id: str = Depends(get_current_tenant),
) -> Dict[str, Any]:
    experts = {}
    for name, cls in EXPERT_REGISTRY.items():
        instance = cls.__new__(cls)
        experts[name] = {
            "name": name,
            "domain_topics": instance.domain_topics if hasattr(instance, "domain_topics") else [],
        }
    return {"experts": experts, "total": len(experts)}


@router.get(
    "/agents/{expert_name}/stats",
    summary="Get expert statistics",
    description="Returns performance metrics for a specific expert.",
)
async def expert_stats(
    expert_name: str,
    tenant_id: str = Depends(get_current_tenant),
) -> Dict[str, Any]:
    if expert_name not in EXPERT_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Expert '{expert_name}' not found")
    metrics = get_metrics()
    return await metrics.get_expert_stats(expert_name)


@router.post(
    "/memory/recall",
    summary="Recall memories",
    description="Search semantically similar memories for a tenant.",
)
async def recall_memory(
    query: str,
    session_id: str | None = None,
    limit: int = 5,
    tenant_id: str = Depends(get_current_tenant),
) -> Dict[str, Any]:
    results = await recall_handler.handle(
        RecallMemoryQuery(
            tenant_id=tenant_id,
            query=query,
            session_id=session_id,
            limit=limit,
        )
    )
    return {"memories": results, "total": len(results)}


@router.get(
    "/audit/{request_id}",
    summary="Get audit log",
    description="Returns the audit trail for a specific request.",
)
async def get_audit_log(
    request_id: str,
    tenant_id: str = Depends(get_current_tenant),
) -> Dict[str, Any]:
    entries = await audit_handler.handle(
        GetAuditLogQuery(tenant_id=tenant_id, request_id=request_id)
    )
    return {"entries": entries, "total": len(entries)}


@router.get(
    "/system/stats",
    summary="System statistics",
    description="Returns overall system metrics including expert usage distribution.",
)
async def system_stats(
    tenant_id: str = Depends(get_current_tenant),
) -> Dict[str, Any]:
    metrics = get_metrics()
    dashboard = get_dashboard_manager()
    return {
        "system": await metrics.get_system_stats(),
        "dashboard_connections": dashboard.get_connection_count(),
    }


@router.get(
    "/health",
    summary="Health check",
    tags=["System"],
)
async def health() -> Dict[str, str]:
    return {"status": "healthy", "service": "phoenix-aaas"}


# --- RAG Ingestion Endpoints ---

@router.post(
    "/memory/ingest/file",
    summary="Ingest a file into semantic memory",
    description="Upload a CSV, JSON, or TXT file to process it and add it to the tenant's semantic memory.",
)
async def ingest_file(
    file: UploadFile = File(...),
    doc_type: str = Form("document"),
    metadata_json: Optional[str] = Form(None),
    tenant_id: str = Depends(get_current_tenant),
) -> Dict[str, Any]:
    import json
    metadata = {}
    if metadata_json:
        try:
            metadata = json.loads(metadata_json)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid metadata_json string")

    content = await file.read()
    from phoenix.memory.ingestion import get_ingestion_service
    service = get_ingestion_service()
    try:
        chunks_count = await service.ingest_file(
            tenant_id=tenant_id,
            filename=file.filename,
            content=content,
            doc_type=doc_type,
            metadata=metadata,
        )
        return {
            "status": "success",
            "filename": file.filename,
            "chunks_ingested": chunks_count,
        }
    except Exception as e:
        logger.error("routes.ingest_file_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


class CloudIngestRequest(BaseModel):
    url: str
    doc_type: str = "document"
    metadata: Optional[Dict[str, Any]] = None


@router.post(
    "/memory/ingest/cloud",
    summary="Ingest a cloud file into semantic memory",
    description="Specify a cloud URL (CSV, JSON, TXT) to download and ingest into the tenant's semantic memory.",
)
async def ingest_cloud(
    request: CloudIngestRequest,
    tenant_id: str = Depends(get_current_tenant),
) -> Dict[str, Any]:
    from phoenix.memory.ingestion import get_ingestion_service
    service = get_ingestion_service()
    try:
        chunks_count = await service.ingest_cloud_data(
            tenant_id=tenant_id,
            url=request.url,
            doc_type=request.doc_type,
            metadata=request.metadata,
        )
        return {
            "status": "success",
            "url": request.url,
            "chunks_ingested": chunks_count,
        }
    except Exception as e:
        logger.error("routes.ingest_cloud_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Cloud ingestion failed: {str(e)}")


# --- LLM Evaluation Summaries ---

@router.get(
    "/evaluation/summary",
    summary="Get LLM-as-a-judge evaluation summary",
    description="Returns average scores for relevance, groundedness, and actionability.",
)
async def evaluation_summary(
    tenant_id: str = Depends(get_current_tenant),
) -> Dict[str, Any]:
    from phoenix.infrastructure.redis.client import get_redis_client
    r = get_redis_client()
    
    count_val = await r.hget("metrics:evaluation:count", "total")
    if not count_val:
        return {
            "average_relevance": 0.0,
            "average_groundedness": 0.0,
            "average_actionability": 0.0,
            "total_evaluations": 0
        }
        
    count = int(count_val)
    relevance = float(await r.hget("metrics:evaluation:relevance", "total") or 0)
    groundedness = float(await r.hget("metrics:evaluation:groundedness", "total_groundedness") or 0)
    actionability = float(await r.hget("metrics:evaluation:actionability", "total_actionability") or 0)
    
    return {
        "average_relevance": round(relevance / count, 2) if count > 0 else 0,
        "average_groundedness": round(groundedness / count, 2) if count > 0 else 0,
        "average_actionability": round(actionability / count, 2) if count > 0 else 0,
        "total_evaluations": count
    }
