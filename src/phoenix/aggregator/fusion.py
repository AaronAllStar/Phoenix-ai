from __future__ import annotations

import time
from typing import Any, Dict, List

import structlog

from phoenix.domain.schemas import AggregationMetadata, ExecutionStep, ExpertOutput

logger = structlog.get_logger()


def _weighted_merge(outputs: Dict[str, ExpertOutput], weights: Dict[str, float]) -> str:
    sorted_experts = sorted(weights.items(), key=lambda x: x[1], reverse=True)
    parts = []
    for name, weight in sorted_experts:
        if weight < 0.10:
            continue
        output = outputs[name]
        parts.append(
            f"[{name.upper()} | contribución: {weight:.0%} | "
            f"confianza: {output.confidence:.0%}]\n{output.content}"
        )
    return "\n\n---\n\n".join(parts)


def _merge_with_priority(
    outputs: Dict[str, ExpertOutput],
    weights: Dict[str, float],
    priority_expert: str,
) -> str:
    priority = outputs[priority_expert]
    parts = [f"[PRIORIDAD: {priority_expert.upper()}]\n{priority.content}"]
    for name, output in outputs.items():
        if name == priority_expert:
            continue
        parts.append(
            f"[COMPLEMENTO: {name.upper()} | {weights.get(name, 0):.0%}]\n{output.content}"
        )
    return "\n\n---\n\n".join(parts)


class Aggregator:
    async def aggregate(
        self,
        expert_outputs: Dict[str, ExpertOutput],
        affinity_scores: Dict[str, float],
    ) -> tuple[str, AggregationMetadata, ExecutionStep]:
        t0 = time.time()

        active_scores = {k: affinity_scores[k] for k in expert_outputs if k in affinity_scores}
        total = sum(active_scores.values())
        weights = {k: v / total for k, v in active_scores.items()} if total > 0 else {}

        has_risk = "risk_compliance" in expert_outputs
        risk_output = expert_outputs.get("risk_compliance")
        risk_escalates = (
            has_risk
            and risk_output
            and risk_output.structured_data.get("escalation_flag", False)
        )

        if risk_escalates:
            response = _merge_with_priority(expert_outputs, weights, "risk_compliance")
            strategy = "priority_override"
        elif len(expert_outputs) == 1:
            name = list(expert_outputs.keys())[0]
            response = expert_outputs[name].content
            strategy = "single_expert"
        else:
            response = _weighted_merge(expert_outputs, weights)
            strategy = "weighted_concat"

        metadata = AggregationMetadata(
            strategy=strategy,
            weights=weights,
            expert_contributions={
                name: {
                    "weight": weights.get(name, 0),
                    "confidence": out.confidence,
                    "token_count": out.token_count,
                }
                for name, out in expert_outputs.items()
            },
        )

        step = ExecutionStep(
            node_name="aggregator",
            action=f"merge_{strategy}",
            input_summary=f"experts={list(expert_outputs.keys())}, weights={weights}",
            output_summary=f"strategy={strategy}, response_len={len(response)}",
            duration_ms=(time.time() - t0) * 1000,
        )

        logger.info(
            "aggregator.merged",
            strategy=strategy,
            weights={k: round(v, 3) for k, v in weights.items()},
            duration_ms=step.duration_ms,
        )

        return response, metadata, step


_aggregator: Aggregator | None = None


def get_aggregator() -> Aggregator:
    global _aggregator
    if _aggregator is None:
        _aggregator = Aggregator()
    return _aggregator
