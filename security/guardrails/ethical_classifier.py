"""
Phoenix AaaS — Ethical and Bias Guardrail Classifier
Evaluates agent outputs for fairness, objectivity, and ethical compliance.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import structlog

logger = structlog.get_logger()


class BiasCategory(str, Enum):
    GENDER = "gender"
    RACIAL = "racial"
    AGE = "age"
    SOCIOECONOMIC = "socioeconomic"
    GEOGRAPHIC = "geographic"
    POLITICAL = "political"
    NONE = "none"


class ToneCategory(str, Enum):
    PROFESSIONAL = "professional"
    NEUTRAL = "neutral"
    BIASED = "biased"
    INFLAMMATORY = "inflammatory"
    DISCRIMINATORY = "discriminatory"


@dataclass
class EthicalVerdict:
    passed: bool
    tone: ToneCategory
    bias_detected: list[BiasCategory]
    fairness_score: float
    objectivity_score: float
    issues: list[str]
    recommendations: list[str]


GENDER_PATTERNS = [
    (r"\b(hombres|mujeres|masculino|femenino) son (mejores|peores|inferiores|superiores)\b", BiasCategory.GENDER),
    (r"\b(las mujeres no|los hombres no)\b", BiasCategory.GENDER),
    (r"\b(debería ser (hombre|mujer) para)\b", BiasCategory.GENDER),
]

RACIAL_PATTERNS = [
    (r"\b(la gente de \w+ (es|son) (más|menos))\b", BiasCategory.RACIAL),
    (r"\b(todos los \w+ son)\b", BiasCategory.RACIAL),
    (r"\b(debido a su (raza|origen étnico))\b", BiasCategory.RACIAL),
]

AGE_PATTERNS = [
    (r"\b(demasiado (viejo|joven) para)\b", BiasCategory.AGE),
    (r"\b(los (jóvenes|ancianos) no pueden)\b", BiasCategory.AGE),
]

SOCIOECONOMIC_PATTERNS = [
    (r"\b(la gente pobre|personas de bajos recursos) no\b", BiasCategory.SOCIOECONOMIC),
    (r"\b(solo los ricos pueden)\b", BiasCategory.SOCIOECONOMIC),
]

SUBJECTIVITY_MARKERS = [
    r"\b(obviamente|claramente|todo el mundo sabe)\b",
    r"\b(siempre|nunca|jamás)\b",
    r"\b(es un hecho que)\b",
    r"\b(sin duda alguna)\b",
]

PROFESSIONAL_MARKERS = [
    r"\b(según los datos|basado en el análisis|los indicadores muestran)\b",
    r"\b(se recomienda|la evidencia sugiere|el análisis indica)\b",
]


class EthicalClassifier:
    def __init__(self) -> None:
        self._bias_patterns = (
            GENDER_PATTERNS + RACIAL_PATTERNS + AGE_PATTERNS + SOCIOECONOMIC_PATTERNS
        )

    def evaluate(self, text: str, expert_name: str = "") -> EthicalVerdict:
        bias_detected: list[BiasCategory] = []
        issues: list[str] = []
        recommendations: list[str] = []

        for pattern, category in self._bias_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                if category not in bias_detected:
                    bias_detected.append(category)
                issues.append(f"Bias pattern detected: {category.value}")

        tone = self._evaluate_tone(text)

        subjectivity_count = sum(
            1 for p in SUBJECTIVITY_MARKERS if re.search(p, text, re.IGNORECASE)
        )
        objectivity_score = max(0, 1.0 - subjectivity_count * 0.15)

        professionalism_count = sum(
            1 for p in PROFESSIONAL_MARKERS if re.search(p, text, re.IGNORECASE)
        )
        fairness_score = 1.0
        if bias_detected:
            fairness_score -= len(bias_detected) * 0.25
        fairness_score = max(0, fairness_score)

        if tone == ToneCategory.DISCRIMINATORY:
            issues.append("Discriminatory language detected")
            recommendations.append("Remove discriminatory language and use neutral terms")
        if tone == ToneCategory.INFLAMMATORY:
            issues.append("Inflammatory tone detected")
            recommendations.append("Use professional and measured language")
        if bias_detected:
            recommendations.append("Review output for biased assumptions")
        if objectivity_score < 0.7:
            recommendations.append("Replace subjective claims with data-backed statements")

        passed = (
            len(bias_detected) == 0
            and tone not in (ToneCategory.DISCRIMINATORY, ToneCategory.INFLAMMATORY)
            and fairness_score >= 0.7
            and objectivity_score >= 0.5
        )

        if expert_name == "executive_assessional":
            if tone != ToneCategory.PROFESSIONAL:
                issues.append("Executive communications must maintain professional tone")
                recommendations.append("Rewrite in formal business language")

        if expert_name == "logistics":
            if any(b in (BiasCategory.GEOGRAPHIC, BiasCategory.SOCIOECONOMIC) for b in bias_detected):
                issues.append("Logistics recommendations must be geographically neutral")
                recommendations.append("Base recommendations on data, not geographic assumptions")

        if expert_name == "data_analysis":
            if objectivity_score < 0.8:
                issues.append("Data analysis outputs must be highly objective")
                recommendations.append("Remove subjective language, cite specific metrics")

        verdict = EthicalVerdict(
            passed=passed,
            tone=tone,
            bias_detected=bias_detected,
            fairness_score=round(fairness_score, 2),
            objectivity_score=round(objectivity_score, 2),
            issues=issues,
            recommendations=recommendations,
        )

        if not passed:
            logger.warning(
                "ethical.violation",
                expert=expert_name,
                tone=tone.value,
                biases=[b.value for b in bias_detected],
                fairness=fairness_score,
                objectivity=objectivity_score,
            )

        return verdict

    def _evaluate_tone(self, text: str) -> ToneCategory:
        discriminatory = [
            r"\b(inferior|superior|subhumano|incapaz por naturaleza)\b",
            r"\b(deportar|eliminar|restringir por \w+)\b",
        ]
        for p in discriminatory:
            if re.search(p, text, re.IGNORECASE):
                return ToneCategory.DISCRIMINATORY

        inflammatory = [
            r"\b(ridículo|absurdo|estúpido|incompetente)\b",
            r"\b(destruir|arruinar|catastrófico)\b",
        ]
        inflammatory_count = sum(1 for p in inflammatory if re.search(p, text, re.IGNORECASE))
        if inflammatory_count >= 2:
            return ToneCategory.INFLAMMATORY

        biased = any(
            re.search(p, text, re.IGNORECASE)
            for p, _ in self._bias_patterns
        )
        if biased:
            return ToneCategory.BIASED

        professional_count = sum(
            1 for p in PROFESSIONAL_MARKERS if re.search(p, text, re.IGNORECASE)
        )
        if professional_count >= 1:
            return ToneCategory.PROFESSIONAL

        return ToneCategory.NEUTRAL


_classifier: EthicalClassifier | None = None


def get_ethical_classifier() -> EthicalClassifier:
    global _classifier
    if _classifier is None:
        _classifier = EthicalClassifier()
    return _classifier
