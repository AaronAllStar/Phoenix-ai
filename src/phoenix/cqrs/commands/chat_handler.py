from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, List
from uuid import uuid4

import structlog

from phoenix.aggregator.fusion import get_aggregator
from phoenix.bus.message_bus import MessageBus, get_message_bus
from phoenix.cqrs.base import CommandHandler, ProcessAgentChatCommand
from phoenix.domain.schemas import (
    AgentChatResponse,
    BusMessage,
    ExecutionStep,
    ExpertOutput,
    MessageType,
)
from phoenix.experts.registry import BaseExpert, EXPERT_REGISTRY
from phoenix.guardrails.pipeline import get_guardrails
from phoenix.infrastructure.embeddings import get_embedding_engine
from phoenix.infrastructure.llm_engine import get_llm_engine
from phoenix.memory.manager import get_memory_manager
from phoenix.infrastructure.db.session import get_session
from phoenix.scaling.cache.semantic_cache import SemanticCacheService
from phoenix.router.moe_router import get_moe_router

logger = structlog.get_logger()


class ProcessAgentChatHandler(CommandHandler[AgentChatResponse]):
    def __init__(self) -> None:
        self.llm = get_llm_engine()
        self.embedder = get_embedding_engine()
        self.bus = get_message_bus()
        self.router = get_moe_router()
        self.aggregator = get_aggregator()
        self.guardrails = get_guardrails()
        self.memory = get_memory_manager()
        self._experts: Dict[str, BaseExpert] = {}

    def _get_expert(self, name: str) -> BaseExpert:
        if name not in self._experts:
            cls = EXPERT_REGISTRY[name]
            self._experts[name] = cls(llm=self.llm, bus=self.bus)
        return self._experts[name]

    async def handle(self, command: ProcessAgentChatCommand) -> AgentChatResponse:
        t0 = time.time()
        execution_trace: List[ExecutionStep] = []
        guardrails_applied: List[str] = []

        is_ok, pre_verdicts, cached = await self.guardrails.pre_check(
            command.request_id, command.tenant_id, command.message
        )
        execution_trace.append(
            self.guardrails.make_execution_step(pre_verdicts, "pre", 0)
        )
        guardrails_applied.extend(v.check_name for v in pre_verdicts)

        if cached is not None:
            logger.info("agent_chat.idempotency_hit", request_id=command.request_id)
            return cached

        # --- Semantic Cache Check ---
        from phoenix.config import get_settings
        settings = get_settings()
        if settings.routing.use_semantic_cache:
            async with get_session() as session:
                cache_service = SemanticCacheService(session, threshold=settings.routing.semantic_cache_threshold)
                cached_resp = await cache_service.get(command.message)
                if cached_resp:
                    # Construct response from cache
                    total_latency = (time.time() - t0) * 1000
                    return AgentChatResponse(
                        request_id=command.request_id,
                        response=cached_resp["response"],
                        experts_selected=cached_resp.get("experts_selected", []),
                        expert_scores=cached_resp.get("expert_scores", {}),
                        routing_reasoning="Cached (Semantic)",
                        latency_ms=round(total_latency, 2),
                        model="cache-hit",
                        aggregation=cached_resp.get("aggregation", {}),
                        execution_trace=execution_trace + [ExecutionStep(
                            node_name="cache", action="hit", input_summary=command.message[:50], 
                            output_summary="semantic_cache_hit", duration_ms=0
                        )]
                    )
        # ----------------------------

        if not is_ok:
            return AgentChatResponse(
                request_id=command.request_id,
                response="[Bloqueado por guardrails] " + "; ".join(
                    v.reason for v in pre_verdicts if not v.passed
                ),
                experts_selected=[],
                expert_scores={},
                routing_reasoning="Blocked by guardrails",
                latency_ms=(time.time() - t0) * 1000,
                model=self.llm.model_info.get("model_path", "unknown"),
                guardrails_applied=guardrails_applied,
                aggregation_metadata={"strategy": "blocked", "weights": {}, "expert_contributions": {}},
                execution_trace=execution_trace,
            )

        recalled_memories, memory_step = await self.memory.recall(
            tenant_id=command.tenant_id,
            query=command.message,
            session_id=command.session_id,
            limit=5,
        )
        execution_trace.append(memory_step)

        context: List[Dict[str, str]] = []
        for mem in recalled_memories:
            context.append({
                "role": "system",
                "content": f"[Memoria {mem['source']}]: {mem['content']}",
            })

        selected, scores, trace = await self.router.route(
            signal=command.message,
            k=command.max_experts,
        )

        if command.force_expert and command.force_expert in EXPERT_REGISTRY:
            if command.force_expert not in selected:
                selected.append(command.force_expert)
                scores[command.force_expert] = 0.5

        execution_trace.append(
            ExecutionStep(
                node_name="router",
                action="select_experts",
                input_summary=f"signal='{command.message[:80]}...'",
                output_summary=f"selected={selected}",
                duration_ms=0,
            )
        )

        expert_outputs: Dict[str, ExpertOutput] = {}

        async def run_expert(name: str) -> None:
            expert = self._get_expert(name)
            output = await expert.execute(
                input_text=command.message,
                context=context,
                affinity_score=scores.get(name, 0.0),
                correlation_id=command.request_id,
            )
            expert_outputs[name] = output
            execution_trace.append(
                ExecutionStep(
                    node_name=f"expert.{name}",
                    action="generate",
                    input_summary=f"affinity={scores.get(name, 0):.3f}",
                    output_summary=f"confidence={output.confidence:.3f}, tokens={output.token_count}",
                    duration_ms=output.latency_ms,
                    parallel_with=[n for n in selected if n != name],
                )
            )

        await asyncio.gather(*[run_expert(name) for name in selected])

        aggregated, agg_metadata, agg_step = await self.aggregator.aggregate(
            expert_outputs, scores
        )
        execution_trace.append(agg_step)

        post_ok, post_verdicts = await self.guardrails.post_check(
            aggregated, command.tenant_id
        )
        guardrails_applied.extend(v.check_name for v in post_verdicts)
        execution_trace.append(
            self.guardrails.make_execution_step(post_verdicts, "post", 0)
        )

        conversation_graph = self.bus.get_conversation_graph(command.request_id)
        self.bus.clear_history()

        await self.memory.store_interaction(
            tenant_id=command.tenant_id,
            session_id=command.session_id,
            request_message=command.message,
            response=aggregated,
            expert_used=",".join(selected),
        )

        await self.guardrails.idempotency.store(
            command.request_id,
            aggregated,
        )

        # --- Store in Semantic Cache ---
        if settings.routing.use_semantic_cache:
            async with get_session() as session:
                cache_service = SemanticCacheService(session)
                await cache_service.set(
                    query_text=command.message,
                    response_json={
                        "response": aggregated,
                        "experts_selected": selected,
                        "expert_scores": {n: round(scores.get(n, 0), 4) for n in selected},
                        "aggregation": agg_metadata.model_dump() if hasattr(agg_metadata, "model_dump") else agg_metadata,
                    }
                )
        # -------------------------------

        total_latency = (time.time() - t0) * 1000

        response = AgentChatResponse(
            request_id=command.request_id,
            response=aggregated,
            experts_selected=selected,
            expert_scores={n: round(scores.get(n, 0), 4) for n in selected},
            routing_reasoning=trace.reasoning,
            latency_ms=round(total_latency, 2),
            model=self.llm.model_info.get("model_path", "unknown"),
            guardrails_applied=guardrails_applied,
            aggregation=agg_metadata,
            execution_trace=execution_trace,
            bus_conversation_graph=conversation_graph,
        )

        logger.info(
            "agent_chat.completed",
            request_id=command.request_id,
            tenant=command.tenant_id,
            experts=selected,
            latency_ms=total_latency,
        )

        # Trigger LLM-as-a-judge evaluation asynchronously in background
        from phoenix.experts.judge import get_judge_service
        judge = get_judge_service()
        asyncio.create_task(
            judge.evaluate(
                tenant_id=command.tenant_id,
                session_id=command.session_id,
                request_id=command.request_id,
                user_message=command.message,
                agent_response=aggregated,
                retrieved_memories=recalled_memories,
            )
        )

        return response


_handler: ProcessAgentChatHandler | None = None


def get_chat_handler() -> ProcessAgentChatHandler:
    global _handler
    if _handler is None:
        _handler = ProcessAgentChatHandler()
    return _handler
