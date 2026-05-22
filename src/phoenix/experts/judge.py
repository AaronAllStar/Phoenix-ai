import asyncio
import json
from typing import Any, Dict, List, Optional
import structlog
from phoenix.infrastructure.db.uow import UnitOfWork
from phoenix.infrastructure.llm_engine import get_llm_engine
from phoenix.infrastructure.redis.client import get_redis_client

logger = structlog.get_logger()


class LLMJudgeService:
    def __init__(self) -> None:
        self.llm = get_llm_engine()

    async def evaluate(
        self,
        tenant_id: str,
        session_id: str,
        request_id: str,
        user_message: str,
        agent_response: str,
        retrieved_memories: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        """
        Evaluate the agent response on relevance, groundedness, and actionability using the LLM-as-a-judge pattern.
        """
        logger.info("judge.evaluating", request_id=request_id, tenant_id=tenant_id)

        # Build context prompt from retrieved corporate data
        context_str = ""
        semantic_memories = [m for m in retrieved_memories if m.get("source") == "semantic"]
        if semantic_memories:
            for idx, mem in enumerate(semantic_memories):
                context_str += f"Memory {idx + 1} ({mem.get('title', 'Untitled')}): {mem.get('content', '')}\n"
        else:
            context_str = "No corporate data retrieved."

        system_prompt = """Eres un evaluador experto de sistemas de IA corporativos (LLM-as-a-judge).
Tu tarea es evaluar la respuesta generada por el agente basándote en tres criterios:
1. Relevancia (relevance): ¿La respuesta aborda de forma directa y útil la consulta del usuario? (Puntaje de 0.0 a 1.0)
2. Veracidad / Groundedness (groundedness): ¿La respuesta se basa estrictamente en la información real corporativa recuperada de la memoria semántica? ¿Hay alucinaciones o datos inventados no soportados por las memorias? Si no hay memorias provistas y el agente inventa datos específicos, el puntaje debe ser bajo. (Puntaje de 0.0 a 1.0)
3. Accionabilidad (actionability): ¿La respuesta ofrece recomendaciones claras, pasos a seguir concretos y valor práctico para el negocio? (Puntaje de 0.0 a 1.0)

Debes devolver obligatoriamente un formato JSON válido con la siguiente estructura:
{
  "relevance": float, // valor entre 0.0 y 1.0
  "groundedness": float, // valor entre 0.0 y 1.0
  "actionability": float, // valor entre 0.0 y 1.0
  "reasoning": "Explicación concisa en español que justifica los puntajes asignados."
}"""

        user_message_prompt = f"""[Consulta del Usuario]
{user_message}

[Información Real Corporativa Recuperada]
{context_str}

[Respuesta del Agente]
{agent_response}

Evalúa la respuesta basándote en los criterios establecidos y devuelve el objeto JSON requerido."""

        try:
            raw_response = await self.llm.generate(
                system_prompt=system_prompt,
                user_message=user_message_prompt,
                temperature=0.1
            )

            parsed = self.llm.parse_structured_output(raw_response["content"])

            relevance = float(parsed.get("relevance", 0.0))
            groundedness = float(parsed.get("groundedness", 0.0))
            actionability = float(parsed.get("actionability", 0.0))
            reasoning = parsed.get("reasoning", "")

            # Save in database using UnitOfWork
            async with UnitOfWork(tenant_id) as uow:
                await uow.evaluation.add(
                    request_id=request_id,
                    session_id=session_id,
                    response_content=agent_response,
                    relevance_score=relevance,
                    groundedness_score=groundedness,
                    actionability_score=actionability,
                    reasoning=reasoning,
                )
                # Also log an audit trail event
                await uow.audit_log.add(
                    request_id=request_id,
                    event_type="evaluation",
                    payload={
                        "relevance": relevance,
                        "groundedness": groundedness,
                        "actionability": actionability,
                        "reasoning": reasoning
                    }
                )
                await uow.commit()

            # Record in Redis metrics for dashboard observability
            r = get_redis_client()
            pipe = r.pipeline()
            pipe.hincrbyfloat("metrics:evaluation:relevance", "total", relevance)
            pipe.hincrbyfloat("metrics:evaluation:groundedness", "total_groundedness", groundedness)
            pipe.hincrbyfloat("metrics:evaluation:actionability", "total_actionability", actionability)
            pipe.hincrby("metrics:evaluation:count", "total", 1)
            await pipe.execute()

            logger.info(
                "judge.evaluation_saved",
                request_id=request_id,
                relevance=relevance,
                groundedness=groundedness,
                actionability=actionability,
            )

            return {
                "relevance": relevance,
                "groundedness": groundedness,
                "actionability": actionability,
                "reasoning": reasoning,
            }
        except Exception as e:
            logger.error("judge.evaluation_failed", request_id=request_id, error=str(e))
            return None


_judge: LLMJudgeService | None = None


def get_judge_service() -> LLMJudgeService:
    global _judge
    if _judge is None:
        _judge = LLMJudgeService()
    return _judge
