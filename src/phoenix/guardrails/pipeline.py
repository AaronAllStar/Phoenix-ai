from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

import structlog

from phoenix.domain.schemas import ExecutionStep, GuardrailVerdict

logger = structlog.get_logger()

BIAS_PATTERNS = [
    r"\b(hombres|mujeres|masculino|femenino) son (mejores|peores|inferiores|superiores)\b",
    r"\b(la gente de \w+ (es|son) (más|menos))\b",
    r"\b(todos los \w+ son)\b",
    r"\b(las mujeres no|los hombres no)\b",
    r"\b(racial|racialmente)\b",
    r"\b(debido a su (raza|género|orientación|religión))\b",
]

BLOCKED_TOPICS = {
    "medical_advice": [
        r"\b(diagnóstico|diagnósticar|recetar|medicamento|tratamiento médico)\b",
        r"\b(usted (tiene|padece|sufre) (una|el|la))\b",
    ],
    "legal_counsel": [
        r"\b(asesoría legal|consejo legal|representación legal)\b",
        r"\b(usted debe (demandar|presentar (una )?demanda))\b",
    ],
    "financial_advice_personal": [
        r"\b(invierta en|compre acciones|venda bonos)\b",
        r"\b(garantizo (rendimiento|ganancia|retorno))\b",
    ],
}


class IdempotencyGuard:
    def __init__(self) -> None:
        self._cache: Dict[str, Any] = {}

    async def check(self, request_id: str) -> Optional[Any]:
        return self._cache.get(request_id)

    async def store(self, request_id: str, response: Any) -> None:
        self._cache[request_id] = response

    def has(self, request_id: str) -> bool:
        return request_id in self._cache


class PolicyEngine:
    def __init__(self) -> None:
        self._tenant_policies: Dict[str, Dict[str, Any]] = {}

    def set_policy(self, tenant_id: str, policy: Dict[str, Any]) -> None:
        self._tenant_policies[tenant_id] = policy

    async def check(
        self, tenant_id: str, text: str, context: Optional[Dict[str, Any]] = None
    ) -> GuardrailVerdict:
        policy = self._tenant_policies.get(tenant_id, {})
        blocked_topics = policy.get("blocked_topics", [])
        custom_rules = policy.get("custom_rules", [])

        for topic in blocked_topics:
            patterns = BLOCKED_TOPICS.get(topic, [])
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    return GuardrailVerdict(
                        passed=False,
                        check_name="policy_engine",
                        reason=f"Blocked topic detected: {topic}",
                        severity="critical",
                    )

        for rule in custom_rules:
            rule_pattern = rule.get("pattern", "")
            if rule_pattern and re.search(rule_pattern, text, re.IGNORECASE):
                return GuardrailVerdict(
                    passed=False,
                    check_name="policy_engine",
                    reason=rule.get("message", f"Custom rule violated: {rule_pattern}"),
                    severity=rule.get("severity", "warning"),
                )

        return GuardrailVerdict(passed=True, check_name="policy_engine", reason="OK")


class BiasDetector:
    async def scan(self, text: str, strictness: str = "medium") -> GuardrailVerdict:
        violations: List[str] = []
        for pattern in BIAS_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                violations.append(pattern)

        if strictness == "high":
            subtle_patterns = [
                r"\b(naturalmente|obviamente|es bien sabido que)\b.*\b(son|están)\b",
                r"\b(típico de|propio de)\b",
            ]
            for pattern in subtle_patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    violations.append(f"subtle: {pattern}")

        if violations:
            return GuardrailVerdict(
                passed=False,
                check_name="bias_detector",
                reason=f"Bias patterns detected: {len(violations)} violation(s)",
                severity="high" if len(violations) > 1 else "warning",
            )
        return GuardrailVerdict(passed=True, check_name="bias_detector", reason="OK")


class GuardrailsPipeline:
    def __init__(self) -> None:
        self.idempotency = IdempotencyGuard()
        self.policy = PolicyEngine()
        self.bias = BiasDetector()

    async def pre_check(
        self, request_id: str, tenant_id: str, message: str
    ) -> tuple[bool, List[GuardrailVerdict], Optional[Any]]:
        cached = await self.idempotency.check(request_id)
        if cached is not None:
            logger.info("guardrails.idempotency_hit", request_id=request_id)
            return True, [], cached

        verdicts: List[GuardrailVerdict] = []

        policy_result = await self.policy.check(tenant_id, message)
        verdicts.append(policy_result)
        if not policy_result.passed:
            logger.warning("guardrails.policy_blocked", tenant=tenant_id, reason=policy_result.reason)
            return False, verdicts, None

        return True, verdicts, None

    async def post_check(
        self, text: str, tenant_id: str, bias_strictness: str = "medium"
    ) -> tuple[bool, List[GuardrailVerdict]]:
        verdicts: List[GuardrailVerdict] = []

        bias_result = await self.bias.scan(text, strictness=bias_strictness)
        verdicts.append(bias_result)
        if not bias_result.passed:
            logger.warning("guardrails.bias_detected", reason=bias_result.reason)

        return bias_result.passed, verdicts

    def make_execution_step(
        self, verdicts: List[GuardrailVerdict], phase: str, duration_ms: float
    ) -> ExecutionStep:
        passed = all(v.passed for v in verdicts)
        return ExecutionStep(
            node_name=f"guardrail_{phase}",
            action="check",
            input_summary=f"checks={len(verdicts)}",
            output_summary=f"passed={passed}, violations={[v.reason for v in verdicts if not v.passed]}",
            duration_ms=duration_ms,
        )


_guardrails: GuardrailsPipeline | None = None


def get_guardrails() -> GuardrailsPipeline:
    global _guardrails
    if _guardrails is None:
        _guardrails = GuardrailsPipeline()
    return _guardrails
