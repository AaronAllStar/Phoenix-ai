from __future__ import annotations

import asyncio
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

import structlog

from phoenix.config import get_settings

logger = structlog.get_logger()

_executor = ThreadPoolExecutor(max_workers=4)


class MockLLMEngine:
    """Mock LLM for testing — returns structured responses without inference."""

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        context: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        if "evaluador experto" in system_prompt.lower() or "llm-as-a-judge" in system_prompt.lower():
            eval_resp = {
                "relevance": 0.95,
                "groundedness": 0.88,
                "actionability": 0.90,
                "reasoning": "La respuesta es altamente relevante y accionable, basada en los datos reales."
            }
            return {
                "content": json.dumps(eval_resp, ensure_ascii=False),
                "latency_ms": 10.0,
                "token_count": 80,
                "prompt_tokens": 120,
                "completion_tokens": 40,
            }

        expert_hint = "general"
        if "logística" in system_prompt.lower() or "supply chain" in system_prompt.lower():
            expert_hint = "logistics"
        elif "analista de datos" in system_prompt.lower() or "dashboard" in system_prompt.lower():
            expert_hint = "data_analysis"
        elif "riesgo" in system_prompt.lower() or "compliance" in system_prompt.lower():
            expert_hint = "risk_compliance"
        elif "estrategia" in system_prompt.lower() or "inversión" in system_prompt.lower():
            expert_hint = "strategic_planning"
        elif "asistente ejecutivo" in system_prompt.lower():
            expert_hint = "executive_assistant"

        mock_responses = {
            "logistics": {
                "content": (
                    "Análisis logístico completado. El SKU-4215 tiene un stock actual de "
                    "150 unidades con un punto de reorden de 200. Con el incremento de demanda "
                    "proyectado del 35% para Q3, se recomienda:\n"
                    "1. Orden inmediata de 500 unidades (lead time: 14 días)\n"
                    "2. Activar proveedor secundario para contingencia\n"
                    "3. Revisar enrutamiento para reducir tiempo de tránsito"
                ),
                "structured": {
                    "tipo": "inventario",
                    "kpis": {"stock_actual": 150, "punto_reorden": 200, "demanda_q3": 540},
                },
                "confidence": 0.85,
                "reasoning": "Análisis basado en niveles de stock y proyecciones de demanda",
            },
            "data_analysis": {
                "content": (
                    "Análisis de datos Q3: La demanda proyectada muestra un incremento "
                    "del 35% respecto a Q2. Tendencia alcista sostenida desde hace 3 meses. "
                    "Anomalía detectada: SKU-4215 tiene variabilidad inusual (+/- 20%)."
                ),
                "structured": {
                    "tipo": "predicción",
                    "data": {"incremento_q3": 0.35, "tendencia": "alcista"},
                },
                "confidence": 0.78,
                "reasoning": "Modelo predictivo basado en datos históricos de 12 meses",
            },
            "risk_compliance": {
                "content": (
                    "EVALUACIÓN DE RIESGO: Nivel ALTO. La transacción TX-98234 presenta "
                    "múltiples indicadores de fraude: monto elevado ($450K), cuenta nueva, "
                    "país de alto riesgo. Se recomienda bloqueo preventivo y escalamiento."
                ),
                "structured": {
                    "risk_level": "alto",
                    "escalation_flag": True,
                },
                "confidence": 0.92,
                "reasoning": "Múltiples factores de riesgo coincidentes",
            },
            "strategic_planning": {
                "content": "Análisis estratégico: Escenario base sugiere crecimiento moderado del 12%.",
                "structured": {"tipo": "escenario"},
                "confidence": 0.7,
                "reasoning": "Análisis de mercado",
            },
            "executive_assistant": {
                "content": "Resumen ejecutivo preparado. 3 acciones priorizadas identificadas.",
                "structured": {"tipo": "resumen"},
                "confidence": 0.8,
                "reasoning": "Síntesis de información",
            },
        }

        resp = mock_responses.get(expert_hint, mock_responses["executive_assistant"])
        return {
            "content": json.dumps(resp, ensure_ascii=False),
            "latency_ms": 50.0,
            "token_count": 150,
            "prompt_tokens": 100,
            "completion_tokens": 50,
        }

    def parse_structured_output(self, raw_output: str) -> Dict[str, Any]:
        try:
            return json.loads(raw_output)
        except json.JSONDecodeError:
            return {"content": raw_output, "structured": False}

    @property
    def is_loaded(self) -> bool:
        return True

    @property
    def model_info(self) -> Dict[str, Any]:
        return {"model_path": "mock", "loaded": True, "mode": "mock"}


class LLMEngine:
    def __init__(self) -> None:
        settings = get_settings()
        self._model_path = settings.llm.model_path
        self._n_ctx = settings.llm.n_ctx
        self._n_gpu_layers = settings.llm.n_gpu_layers
        self._n_threads = settings.llm.n_threads
        self._max_tokens = settings.llm.max_tokens
        self._default_temperature = settings.llm.temperature
        self._model: Any = None
        self._loaded = False

    def _load_model(self) -> None:
        if self._loaded:
            return
        try:
            from llama_cpp import Llama

            logger.info("llm.loading_model", path=self._model_path)
            self._model = Llama(
                model_path=self._model_path,
                n_ctx=self._n_ctx,
                n_gpu_layers=self._n_gpu_layers,
                n_threads=self._n_threads,
                verbose=False,
            )
            self._loaded = True
            logger.info("llm.model_loaded", path=self._model_path)
        except Exception as e:
            logger.error("llm.load_failed", error=str(e))
            raise

    def _generate_sync(
        self,
        system_prompt: str,
        user_message: str,
        context: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        self._load_model()

        messages = [{"role": "system", "content": system_prompt}]
        if context:
            for ctx in context:
                messages.append({"role": ctx.get("role", "user"), "content": ctx.get("content", "")})
        messages.append({"role": "user", "content": user_message})

        temp = temperature if temperature is not None else self._default_temperature
        tokens = max_tokens or self._max_tokens

        t0 = time.time()
        response = self._model.create_chat_completion(
            messages=messages,
            temperature=temp,
            max_tokens=tokens,
        )
        latency_ms = (time.time() - t0) * 1000

        content = response["choices"][0]["message"]["content"]
        usage = response.get("usage", {})

        return {
            "content": content,
            "latency_ms": latency_ms,
            "token_count": usage.get("total_tokens", 0),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
        }

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        context: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            _executor,
            lambda: self._generate_sync(
                system_prompt, user_message, context, temperature, max_tokens
            ),
        )
        return result

    def parse_structured_output(self, raw_output: str) -> Dict[str, Any]:
        json_match = re.search(r"```json\s*(.*?)\s*```", raw_output, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        try:
            return json.loads(raw_output)
        except json.JSONDecodeError:
            pass

        json_match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", raw_output, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass

        return {"content": raw_output, "structured": False}

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def model_info(self) -> Dict[str, Any]:
        return {
            "model_path": self._model_path,
            "n_ctx": self._n_ctx,
            "n_gpu_layers": self._n_gpu_layers,
            "loaded": self._loaded,
        }


class RemoteLLMEngine:
    """Client for remote LLM inference (vLLM, TGI, OpenAI compatible)."""

    def __init__(self) -> None:
        settings = get_settings()
        self.url = settings.llm.remote_url
        self.api_key = settings.llm.api_key
        self.default_temp = settings.llm.temperature
        self.max_tokens = settings.llm.max_tokens

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        context: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        import httpx

        messages = [{"role": "system", "content": system_prompt}]
        if context:
            messages.extend(context)
        messages.append({"role": "user", "content": user_message})

        payload = {
            "model": "default",
            "messages": messages,
            "temperature": temperature or self.default_temp,
            "max_tokens": max_tokens or self.max_tokens,
        }

        t0 = time.time()
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.url}/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=60.0,
            )
            response.raise_for_status()
            data = response.json()
        latency_ms = (time.time() - t0) * 1000

        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})

        return {
            "content": content,
            "latency_ms": latency_ms,
            "token_count": usage.get("total_tokens", 0),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
        }

    def parse_structured_output(self, raw_output: str) -> Dict[str, Any]:
        # Use the same logic as LLMEngine
        return LLMEngine().parse_structured_output(raw_output)

    @property
    def is_loaded(self) -> bool:
        return True

    @property
    def model_info(self) -> Dict[str, Any]:
        return {"remote_url": self.url, "mode": "remote"}


_llm_engine: LLMEngine | MockLLMEngine | RemoteLLMEngine | None = None


def get_llm_engine() -> LLMEngine | MockLLMEngine | RemoteLLMEngine:
    global _llm_engine
    if _llm_engine is None:
        settings = get_settings()
        mode = os.environ.get("LLM_MODE", settings.llm.mode)
        
        if mode == "mock" or os.environ.get("LLM_USE_MOCK") == "1":
            logger.info("llm.using_mock_engine")
            _llm_engine = MockLLMEngine()
        elif mode == "remote":
            logger.info("llm.using_remote_engine", url=settings.llm.remote_url)
            _llm_engine = RemoteLLMEngine()
        else:
            _llm_engine = LLMEngine()
    return _llm_engine
