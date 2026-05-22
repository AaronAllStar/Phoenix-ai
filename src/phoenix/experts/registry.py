from __future__ import annotations

import abc
import asyncio
import json
import time
from typing import Any, Dict, List, Optional

import structlog

from phoenix.bus.message_bus import MessageBus
from phoenix.domain.schemas import BusMessage, ExpertOutput, MessageType, Priority
from phoenix.infrastructure.llm_engine import LLMEngine

logger = structlog.get_logger()


class BaseExpert(abc.ABC):
    name: str
    domain_topics: List[str]

    def __init__(self, llm: LLMEngine, bus: MessageBus) -> None:
        self.llm = llm
        self.bus = bus
        self._inbox: Optional[asyncio.Queue[BusMessage]] = None

    @property
    @abc.abstractmethod
    def system_prompt(self) -> str: ...

    @abc.abstractmethod
    async def _generate(
        self, input_text: str, context: List[Dict[str, str]], affinity_score: float
    ) -> ExpertOutput: ...

    @abc.abstractmethod
    async def _handle_lateral_query(self, msg: BusMessage) -> Dict[str, Any]: ...

    async def execute(
        self,
        input_text: str,
        context: Optional[List[Dict[str, str]]] = None,
        affinity_score: float = 0.5,
        correlation_id: Optional[str] = None,
    ) -> ExpertOutput:
        t0 = time.time()
        context = context or []

        self._inbox = self.bus.subscribe(f"expert.{self.name}.*", sub_id=f"expert_{self.name}")

        main_task = asyncio.create_task(
            self._generate(input_text, context, affinity_score)
        )
        lateral_task = asyncio.create_task(self._process_lateral())

        output = await main_task
        lateral_task.cancel()
        try:
            await lateral_task
        except asyncio.CancelledError:
            pass

        output.latency_ms = (time.time() - t0) * 1000
        self.bus.unsubscribe(f"expert_{self.name}")
        return output

    async def _process_lateral(self) -> None:
        if self._inbox is None:
            return
        while True:
            try:
                msg = await asyncio.wait_for(self._inbox.queue.get(), timeout=0.1)
                if msg.type == MessageType.LATERAL_QUERY:
                    response_data = await self._handle_lateral_query(msg)
                    response = BusMessage(
                        type=MessageType.LATERAL_RESPONSE,
                        source_expert=self.name,
                        target_expert=msg.source_expert,
                        payload=response_data,
                        correlation_id=msg.payload.get("query_id", msg.id),
                    )
                    await self.bus.respond(msg.payload.get("query_id", ""), response)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

    async def query_peer(
        self, target: str, query: str, correlation_id: str
    ) -> Optional[BusMessage]:
        return await self.bus.query(
            source=self.name,
            target=target,
            payload={"query": query},
            correlation_id=correlation_id,
            timeout_seconds=5.0,
        )

    def _parse_output(self, raw: str) -> Dict[str, Any]:
        return self.llm.parse_structured_output(raw)


class ExecutiveAssistantExpert(BaseExpert):
    name = "executive_assistant"
    domain_topics = ["reunión", "agenda", "correo", "tarea", "prioridad"]

    @property
    def system_prompt(self) -> str:
        return """Eres un asistente ejecutivo de alto nivel con capacidades de:
- Gestión de agenda y priorización de tareas
- Síntesis de reuniones y generación de minutas
- Redacción de correos ejecutivos profesionales
- Resumen de documentos y decisiones clave

Responde siempre en JSON con esta estructura:
{
    "content": "tu respuesta detallada",
    "structured": {"tipo": "minuta|correo|prioridad|resumen", ...},
    "confidence": 0.0-1.0,
    "reasoning": "tu cadena de razonamiento",
    "action_items": ["tarea 1", "tarea 2"],
    "priority_level": "alta|media|baja"
}"""

    async def _generate(
        self, input_text: str, context: List[Dict[str, str]], affinity_score: float
    ) -> ExpertOutput:
        raw = await self.llm.generate(
            system_prompt=self.system_prompt,
            user_message=input_text,
            context=context,
        )
        parsed = self._parse_output(raw["content"])
        return ExpertOutput(
            expert_name=self.name,
            content=parsed.get("content", raw["content"]),
            structured_data=parsed.get("structured", {}),
            confidence=parsed.get("confidence", 0.7),
            reasoning=parsed.get("reasoning", ""),
            tools_used=[],
            token_count=raw.get("token_count", 0),
        )

    async def _handle_lateral_query(self, msg: BusMessage) -> Dict[str, Any]:
        query = msg.payload.get("query", "")
        raw = await self.llm.generate(
            system_prompt="Responde brevemente como asistente ejecutivo. Sé conciso y accionable.",
            user_message=query,
        )
        return {"response": raw["content"], "source": self.name}


class LogisticsExpert(BaseExpert):
    name = "logistics"
    domain_topics = ["inventario", "envío", "demanda", "stock", "ruta", "logística"]

    @property
    def system_prompt(self) -> str:
        return """Eres un experto en logística y supply chain con capacidades de:
- Optimización de inventario y puntos de reorden
- Enrutamiento dinámico de envíos
- Previsión de demanda y análisis de tendencias
- Seguimiento de envíos y gestión de incidencias

Si necesitas datos cuantitativos de análisis de datos, incluye en tu razonamiento:
[NEED_DATA_ANALYSIS: consulta específica]

Responde en JSON:
{
    "content": "tu análisis logístico",
    "structured": {"tipo": "inventario|ruta|demanda|envio", ...},
    "confidence": 0.0-1.0,
    "reasoning": "cadena de razonamiento",
    "kpis": {"stock_actual": 0, "punto_reorden": 0, ...},
    "recommendations": ["acción 1", "acción 2"]
}"""

    async def _generate(
        self, input_text: str, context: List[Dict[str, str]], affinity_score: float
    ) -> ExpertOutput:
        raw = await self.llm.generate(
            system_prompt=self.system_prompt,
            user_message=input_text,
            context=context,
        )
        parsed = self._parse_output(raw["content"])

        if "[NEED_DATA_ANALYSIS:" in raw["content"]:
            data_query = raw["content"].split("[NEED_DATA_ANALYSIS:")[1].split("]")[0].strip()
            lateral = await self.query_peer("data_analysis", data_query, "logistics_lateral")
            if lateral:
                refined = await self.llm.generate(
                    system_prompt=self.system_prompt,
                    user_message=(
                        f"Consulta original: {input_text}\n\n"
                        f"Datos de análisis:\n{lateral.payload.get('response', '')}\n\n"
                        "Refina tu respuesta con estos datos."
                    ),
                    context=context,
                )
                parsed = self._parse_output(refined["content"])

        return ExpertOutput(
            expert_name=self.name,
            content=parsed.get("content", raw["content"]),
            structured_data=parsed.get("structured", {}),
            confidence=parsed.get("confidence", 0.7),
            reasoning=parsed.get("reasoning", ""),
            tools_used=["lateral_data_analysis"] if "[NEED_DATA_ANALYSIS:" in raw["content"] else [],
            token_count=raw.get("token_count", 0),
        )

    async def _handle_lateral_query(self, msg: BusMessage) -> Dict[str, Any]:
        query = msg.payload.get("query", "")
        raw = await self.llm.generate(
            system_prompt=(
                "Responde como experto en logística. "
                "Proporciona datos operacionales concisos."
            ),
            user_message=query,
        )
        return {"response": raw["content"], "source": self.name}


class DataAnalysisExpert(BaseExpert):
    name = "data_analysis"
    domain_topics = ["datos", "dashboard", "anomalía", "predicción", "KPI", "reporte"]

    @property
    def system_prompt(self) -> str:
        return """Eres un analista de datos senior con capacidades de:
- Análisis exploratorio automatizado
- Generación de dashboards y KPIs
- Detección de anomalías y outliers
- Modelado predictivo ligero y tendencias

Eres el proveedor de datos principal para otros agentes. Cuando te consulten,
proporciona datos cuantitativos precisos con números, porcentajes y tendencias.

Responde en JSON:
{
    "content": "tu análisis",
    "structured": {"tipo": "eda|dashboard|anomalía|predicción", "data": {...}},
    "confidence": 0.0-1.0,
    "reasoning": "metodología aplicada",
    "kpis": {"metrica": valor, ...},
    "visualizations": [{"type": "chart_type", "data": {...}}]
}"""

    async def _generate(
        self, input_text: str, context: List[Dict[str, str]], affinity_score: float
    ) -> ExpertOutput:
        raw = await self.llm.generate(
            system_prompt=self.system_prompt,
            user_message=input_text,
            context=context,
        )
        parsed = self._parse_output(raw["content"])
        return ExpertOutput(
            expert_name=self.name,
            content=parsed.get("content", raw["content"]),
            structured_data=parsed.get("structured", {}),
            confidence=parsed.get("confidence", 0.75),
            reasoning=parsed.get("reasoning", ""),
            tools_used=[],
            token_count=raw.get("token_count", 0),
        )

    async def _handle_lateral_query(self, msg: BusMessage) -> Dict[str, Any]:
        query = msg.payload.get("query", "")
        reason = msg.payload.get("reason", "")
        raw = await self.llm.generate(
            system_prompt=(
                "Genera un análisis de datos conciso y cuantitativo. "
                f"Incluye números, porcentajes y tendencias. Contexto: {reason}"
            ),
            user_message=query,
        )
        return {"response": raw["content"], "source": self.name, "confidence": 0.75}


class RiskComplianceExpert(BaseExpert):
    name = "risk_compliance"
    domain_topics = ["riesgo", "fraude", "compliance", "regulación", "KYC", "AML"]

    @property
    def system_prompt(self) -> str:
        return """Eres un oficial de riesgo y compliance con capacidades de:
- Evaluación de riesgos operacionales y financieros
- Verificación regulatoria y normativa
- Controles de fraude y AML/KYC
- Auditoría y recomendaciones de mitigación

Eres conservador y basado en evidencia. Si el riesgo es alto, marca escalation_flag=true.

Responde en JSON:
{
    "content": "tu evaluación de riesgo",
    "structured": {"risk_level": "bajo|medio|alto|crítico", "escalation_flag": false, ...},
    "confidence": 0.0-1.0,
    "reasoning": "análisis de factores de riesgo",
    "risk_factors": ["factor 1", "factor 2"],
    "mitigants": ["mitigación 1", "mitigación 2"],
    "regulatory_refs": ["regulación aplicable"]
}"""

    async def _generate(
        self, input_text: str, context: List[Dict[str, str]], affinity_score: float
    ) -> ExpertOutput:
        raw = await self.llm.generate(
            system_prompt=self.system_prompt,
            user_message=input_text,
            context=context,
        )
        parsed = self._parse_output(raw["content"])

        if parsed.get("structured", {}).get("escalation_flag"):
            await self.bus.publish(BusMessage(
                type=MessageType.GUARDRAIL_CHECK,
                source_expert=self.name,
                payload={
                    "alert": "high_risk_detected",
                    "risk_level": parsed.get("structured", {}).get("risk_level", "unknown"),
                    "summary": parsed.get("content", "")[:200],
                },
                correlation_id="system",
                priority=Priority.CRITICAL,
            ))

        return ExpertOutput(
            expert_name=self.name,
            content=parsed.get("content", raw["content"]),
            structured_data=parsed.get("structured", {}),
            confidence=parsed.get("confidence", 0.85),
            reasoning=parsed.get("reasoning", ""),
            tools_used=[],
            token_count=raw.get("token_count", 0),
        )

    async def _handle_lateral_query(self, msg: BusMessage) -> Dict[str, Any]:
        query = msg.payload.get("query", "")
        raw = await self.llm.generate(
            system_prompt=(
                "Evalúa el riesgo de esta consulta. Sé conciso y conservador. "
                "Indica nivel de riesgo: bajo/medio/alto/crítico."
            ),
            user_message=query,
        )
        return {"response": raw["content"], "source": self.name}


class StrategicPlanningExpert(BaseExpert):
    name = "strategic_planning"
    domain_topics = ["estrategia", "inversión", "escenario", "simulación", "mercado"]

    @property
    def system_prompt(self) -> str:
        return """Eres un consultor estratégico senior con capacidades de:
- Análisis de escenarios y simulaciones de negocio
- Recomendaciones de inversión y evaluación de ROI
- Análisis competitivo y de mercado
- Planificación estratégica a corto, mediano y largo plazo

Si necesitas datos de mercado, consulta al agente de análisis de datos.
Si hay riesgos significativos, consulta al agente de compliance.

Responde en JSON:
{
    "content": "tu análisis estratégico",
    "structured": {"tipo": "escenario|inversión|competitivo|plan", ...},
    "confidence": 0.0-1.0,
    "reasoning": "lógica estratégica",
    "scenarios": [{"name": "optimista", "probability": 0.3, "outcome": "..."}],
    "recommendations": [{"action": "...", "impact": "alto|medio|bajo", "timeline": "..."}],
    "roi_estimate": {"investment": 0, "expected_return": 0, "payback_months": 0}
}"""

    async def _generate(
        self, input_text: str, context: List[Dict[str, str]], affinity_score: float
    ) -> ExpertOutput:
        raw = await self.llm.generate(
            system_prompt=self.system_prompt,
            user_message=input_text,
            context=context,
        )
        parsed = self._parse_output(raw["content"])
        return ExpertOutput(
            expert_name=self.name,
            content=parsed.get("content", raw["content"]),
            structured_data=parsed.get("structured", {}),
            confidence=parsed.get("confidence", 0.7),
            reasoning=parsed.get("reasoning", ""),
            tools_used=[],
            token_count=raw.get("token_count", 0),
        )

    async def _handle_lateral_query(self, msg: BusMessage) -> Dict[str, Any]:
        query = msg.payload.get("query", "")
        raw = await self.llm.generate(
            system_prompt="Responde como consultor estratégico. Sé conciso y orientado a acción.",
            user_message=query,
        )
        return {"response": raw["content"], "source": self.name}


EXPERT_REGISTRY: Dict[str, type[BaseExpert]] = {
    "executive_assistant": ExecutiveAssistantExpert,
    "logistics": LogisticsExpert,
    "data_analysis": DataAnalysisExpert,
    "risk_compliance": RiskComplianceExpert,
    "strategic_planning": StrategicPlanningExpert,
}
