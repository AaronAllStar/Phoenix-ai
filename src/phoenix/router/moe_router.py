from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import structlog

from phoenix.config import get_settings
from phoenix.domain.schemas import ExecutionStep, RoutingTrace
from phoenix.infrastructure.embeddings import get_embedding_engine

logger = structlog.get_logger()


EXPERT_PROFILES: Dict[str, Dict[str, Any]] = {
    "executive_assistant": {
        "description": "Gestión ejecutiva, agenda, síntesis de reuniones, redacción de correos, priorización de tareas",
        "keywords": ["reunión", "agenda", "correo", "prioridad", "síntesis", "tarea", "ejecutivo", "planificación", "minutas", "resumen"],
        "priority_boost": 1.0,
    },
    "logistics": {
        "description": "Supply chain, inventario, envíos, demanda, enrutamiento, seguimiento",
        "keywords": ["inventario", "envío", "demanda", "stock", "ruta", "logística", "cadena", "suministro", "transporte", "warehouse"],
        "priority_boost": 1.0,
    },
    "data_analysis": {
        "description": "Análisis de datos, dashboards, anomalías, predicción, KPIs, reportes",
        "keywords": ["datos", "dashboard", "anomalía", "predicción", "análisis", "KPI", "reporte", "tendencia", "métrica", "gráfico"],
        "priority_boost": 1.0,
    },
    "risk_compliance": {
        "description": "Riesgo operacional, regulatorio, fraude, compliance, auditoría",
        "keywords": ["riesgo", "fraude", "compliance", "regulación", "KYC", "AML", "auditoría", "control", "normativa", "sanción"],
        "priority_boost": 1.3,
    },
    "strategic_planning": {
        "description": "Estrategia, inversión, escenarios, simulación, análisis competitivo",
        "keywords": ["estrategia", "inversión", "escenario", "simulación", "mercado", "competencia", "crecimiento", "expansión", "ROI", "plan"],
        "priority_boost": 1.0,
    },
}


def _softmax(scores: Dict[str, float]) -> Dict[str, float]:
    names = list(scores.keys())
    values = np.array(list(scores.values()))
    exp_values = np.exp(values - np.max(values))
    softmax_values = exp_values / exp_values.sum()
    return dict(zip(names, softmax_values.tolist()))


def _generate_reasoning(
    raw_scores: Dict[str, float],
    softmax_scores: Dict[str, float],
    selected: List[str],
) -> str:
    parts = []
    for name in selected:
        parts.append(
            f"{name}: similitud={raw_scores[name]:.3f}, "
            f"afinidad={softmax_scores[name]:.3f} ({softmax_scores[name]:.0%})"
        )
    return (
        f"Análisis semántico contra {len(raw_scores)} perfiles. "
        f"Seleccionados: {', '.join(selected)}. " + " | ".join(parts)
    )


class MoERouter:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._expert_profiles = EXPERT_PROFILES
        self._profile_embeddings: Optional[Dict[str, np.ndarray]] = None

    async def _ensure_profile_embeddings(self) -> Dict[str, np.ndarray]:
        if self._profile_embeddings is not None:
            return self._profile_embeddings

        embedder = get_embedding_engine()
        profile_texts = {
            name: f"{p['description']} {' '.join(p['keywords'])}"
            for name, p in self._expert_profiles.items()
        }
        names = list(profile_texts.keys())
        texts = list(profile_texts.values())
        embeddings = await embedder.encode(texts)
        self._profile_embeddings = dict(zip(names, embeddings))
        return self._profile_embeddings

    async def route(
        self,
        signal: str,
        signal_embedding: Optional[List[float]] = None,
        k: int = 2,
        threshold: Optional[float] = None,
        tenant_overrides: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[str], Dict[str, float], RoutingTrace]:
        t0 = time.time()
        threshold = threshold or self._settings.routing.threshold
        profiles = await self._ensure_profile_embeddings()
        embedder = get_embedding_engine()

        if signal_embedding is not None:
            sig_emb = np.array(signal_embedding)
        else:
            sig_emb = np.array(await embedder.encode_single(signal))

        raw_scores: Dict[str, float] = {}
        for name, profile_emb in profiles.items():
            sim = float(np.dot(sig_emb, profile_emb) / (
                np.linalg.norm(sig_emb) * np.linalg.norm(profile_emb) + 1e-8
            ))
            raw_scores[name] = sim

        boosted = {}
        for name, score in raw_scores.items():
            boost = self._expert_profiles[name]["priority_boost"]
            if tenant_overrides and "expert_weights_override" in tenant_overrides:
                boost *= tenant_overrides["expert_weights_override"].get(name, 1.0)
            boosted[name] = score * boost

        blocked = set()
        if tenant_overrides and "blocked_experts" in tenant_overrides:
            blocked = set(tenant_overrides["blocked_experts"])
        for name in blocked:
            boosted.pop(name, None)

        softmax_scores = _softmax(boosted)

        sorted_experts = sorted(softmax_scores.items(), key=lambda x: x[1], reverse=True)
        selected = [(name, score) for name, score in sorted_experts if score >= threshold][:k]
        if not selected:
            selected = [sorted_experts[0]]

        selected_names = [name for name, _ in selected]

        trace = RoutingTrace(
            input_embedding_dim=len(sig_emb),
            expert_scores_raw=raw_scores,
            expert_scores_softmax=softmax_scores,
            selected_experts=selected_names,
            selection_threshold=threshold,
            k_requested=k,
            k_selected=len(selected),
            override_applied=bool(tenant_overrides),
            override_reason=str(tenant_overrides) if tenant_overrides else None,
            reasoning=_generate_reasoning(raw_scores, softmax_scores, selected_names),
        )

        step = ExecutionStep(
            node_name="router",
            action="select_experts",
            input_summary=f"signal='{signal[:80]}...'",
            output_summary=f"selected={selected_names}, scores={[f'{s:.3f}' for _, s in selected]}",
            duration_ms=(time.time() - t0) * 1000,
        )

        logger.info(
            "router.decision",
            selected=selected_names,
            scores={n: round(s, 4) for n, s in selected},
            duration_ms=step.duration_ms,
        )

        return selected_names, softmax_scores, trace


_router_instance: MoERouter | None = None


def get_moe_router() -> MoERouter:
    global _router_instance
    if _router_instance is None:
        _router_instance = MoERouter()
    return _router_instance
