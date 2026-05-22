"""
Phoenix AaaS — Expert Evaluation Metrics Framework
Domain-specific metrics for each expert type.
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger()


@dataclass
class EvalResult:
    expert_name: str
    metric_name: str
    score: float
    details: dict[str, Any] = field(default_factory=dict)
    passed: bool = True


class ExpertEvaluator(ABC):
    @abstractmethod
    def evaluate(self, predictions: list[dict], ground_truth: list[dict]) -> list[EvalResult]:
        ...


class ExecutiveAssistantEvaluator(ExpertEvaluator):
    """Metrics: scheduling precision, email tone, priority accuracy."""

    def evaluate(self, predictions: list[dict], ground_truth: list[dict]) -> list[EvalResult]:
        results = []

        # Scheduling precision: correct time/date extraction
        schedule_correct = 0
        for pred, gt in zip(predictions, ground_truth):
            if pred.get("scheduled_time") == gt.get("scheduled_time"):
                schedule_correct += 1
        precision = schedule_correct / len(predictions) if predictions else 0
        results.append(EvalResult(
            expert_name="executive_assistant",
            metric_name="scheduling_precision",
            score=precision,
            details={"correct": schedule_correct, "total": len(predictions)},
            passed=precision >= 0.8,
        ))

        # Action item completeness
        action_recall_scores = []
        for pred, gt in zip(predictions, ground_truth):
            pred_actions = set(pred.get("action_items", []))
            gt_actions = set(gt.get("action_items", []))
            if gt_actions:
                recall = len(pred_actions & gt_actions) / len(gt_actions)
                action_recall_scores.append(recall)
        avg_recall = sum(action_recall_scores) / len(action_recall_scores) if action_recall_scores else 0
        results.append(EvalResult(
            expert_name="executive_assistant",
            metric_name="action_item_recall",
            score=avg_recall,
            passed=avg_recall >= 0.7,
        ))

        return results


class LogisticsEvaluator(ExpertEvaluator):
    """Metrics: forecast error (MAPE), inventory recommendation accuracy."""

    def evaluate(self, predictions: list[dict], ground_truth: list[dict]) -> list[EvalResult]:
        results = []

        # MAPE for demand forecasting
        errors = []
        for pred, gt in zip(predictions, ground_truth):
            if gt.get("actual_demand") and pred.get("forecast_units"):
                actual = gt["actual_demand"]
                predicted = pred["forecast_units"]
                if actual > 0:
                    errors.append(abs(actual - predicted) / actual)
        mape = (sum(errors) / len(errors) * 100) if errors else 0
        results.append(EvalResult(
            expert_name="logistics",
            metric_name="forecast_mape",
            score=mape,
            details={"mape_percent": round(mape, 2)},
            passed=mape <= 15,
        ))

        # Inventory decision accuracy
        correct_decisions = 0
        total = 0
        for pred, gt in zip(predictions, ground_truth):
            if "correct_action" in gt:
                total += 1
                if pred.get("recommendation") == gt["correct_action"]:
                    correct_decisions += 1
        accuracy = correct_decisions / total if total > 0 else 0
        results.append(EvalResult(
            expert_name="logistics",
            metric_name="inventory_decision_accuracy",
            score=accuracy,
            passed=accuracy >= 0.85,
        ))

        return results


class DataAnalysisEvaluator(ExpertEvaluator):
    """Metrics: dashboard fidelity, anomaly detection F1, statistical accuracy."""

    def evaluate(self, predictions: list[dict], ground_truth: list[dict]) -> list[EvalResult]:
        results = []

        # KPI accuracy: generated values match expected values
        kpi_correct = 0
        kpi_total = 0
        for pred, gt in zip(predictions, ground_truth):
            pred_kpis = {k["name"]: k["value"] for k in pred.get("kpis", [])}
            gt_kpis = {k["name"]: k["value"] for k in gt.get("kpis", [])}
            for name, expected in gt_kpis.items():
                kpi_total += 1
                if name in pred_kpis and pred_kpis[name] == expected:
                    kpi_correct += 1
        kpi_accuracy = kpi_correct / kpi_total if kpi_total > 0 else 0
        results.append(EvalResult(
            expert_name="data_analysis",
            metric_name="dashboard_fidelity",
            score=kpi_accuracy,
            passed=kpi_accuracy >= 0.9,
        ))

        # Anomaly detection F1
        true_positives = 0
        false_positives = 0
        false_negatives = 0
        for pred, gt in zip(predictions, ground_truth):
            pred_anomalies = set(pred.get("anomaly_dates", []))
            gt_anomalies = set(gt.get("anomaly_dates", []))
            true_positives += len(pred_anomalies & gt_anomalies)
            false_positives += len(pred_anomalies - gt_anomalies)
            false_negatives += len(gt_anomalies - pred_anomalies)
        precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0
        recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        results.append(EvalResult(
            expert_name="data_analysis",
            metric_name="anomaly_detection_f1",
            score=f1,
            details={"precision": precision, "recall": recall},
            passed=f1 >= 0.7,
        ))

        return results


class RiskComplianceEvaluator(ExpertEvaluator):
    """Metrics: false positive rate, risk classification accuracy, escalation precision."""

    def evaluate(self, predictions: list[dict], ground_truth: list[dict]) -> list[EvalResult]:
        results = []

        # False positive rate (legitimate transactions flagged as fraud)
        false_positives = 0
        true_negatives = 0
        for pred, gt in zip(predictions, ground_truth):
            if gt.get("is_fraud") is False:
                true_negatives += 1
                if pred.get("risk_level") in ("high", "critical"):
                    false_positives += 1
        fpr = false_positives / (false_positives + true_negatives) if (false_positives + true_negatives) > 0 else 0
        results.append(EvalResult(
            expert_name="risk_compliance",
            metric_name="false_positive_rate",
            score=fpr,
            details={"fpr": round(fpr, 4)},
            passed=fpr <= 0.05,
        ))

        # Risk level classification accuracy
        correct = 0
        for pred, gt in zip(predictions, ground_truth):
            if pred.get("risk_level") == gt.get("risk_level"):
                correct += 1
        accuracy = correct / len(predictions) if predictions else 0
        results.append(EvalResult(
            expert_name="risk_compliance",
            metric_name="risk_classification_accuracy",
            score=accuracy,
            passed=accuracy >= 0.85,
        ))

        # Escalation precision
        escalation_correct = 0
        escalation_total = 0
        for pred, gt in zip(predictions, ground_truth):
            if gt.get("should_escalate") is not None:
                escalation_total += 1
                if pred.get("escalation_flag") == gt["should_escalate"]:
                    escalation_correct += 1
        escalation_precision = escalation_correct / escalation_total if escalation_total > 0 else 0
        results.append(EvalResult(
            expert_name="risk_compliance",
            metric_name="escalation_precision",
            score=escalation_precision,
            passed=escalation_precision >= 0.9,
        ))

        return results


class StrategicPlanningEvaluator(ExpertEvaluator):
    """Metrics: recommendation coherence, ROI estimation accuracy, scenario completeness."""

    def evaluate(self, predictions: list[dict], ground_truth: list[dict]) -> list[EvalResult]:
        results = []

        # Scenario completeness: all 3 scenarios present with probabilities summing to 1
        complete = 0
        for pred in predictions:
            scenarios = pred.get("scenarios", [])
            if len(scenarios) >= 3:
                prob_sum = sum(s.get("probability", 0) for s in scenarios)
                if abs(prob_sum - 1.0) < 0.05:
                    complete += 1
        completeness = complete / len(predictions) if predictions else 0
        results.append(EvalResult(
            expert_name="strategic_planning",
            metric_name="scenario_completeness",
            score=completeness,
            passed=completeness >= 0.8,
        ))

        # ROI estimation error
        roi_errors = []
        for pred, gt in zip(predictions, ground_truth):
            if gt.get("actual_roi") and pred.get("roi_estimate"):
                error = abs(gt["actual_roi"] - pred["roi_estimate"]) / gt["actual_roi"]
                roi_errors.append(error)
        avg_error = sum(roi_errors) / len(roi_errors) if roi_errors else 0
        results.append(EvalResult(
            expert_name="strategic_planning",
            metric_name="roi_estimation_error",
            score=avg_error,
            details={"mean_error": round(avg_error, 4)},
            passed=avg_error <= 0.2,
        ))

        # Recommendation coherence (all recommendations have impact + timeline)
        coherent = 0
        for pred in predictions:
            recs = pred.get("recommendations", [])
            if recs and all("impact" in r and "timeline" in r for r in recs):
                coherent += 1
        coherence = coherent / len(predictions) if predictions else 0
        results.append(EvalResult(
            expert_name="strategic_planning",
            metric_name="recommendation_coherence",
            score=coherence,
            passed=coherence >= 0.9,
        ))

        return results


EVALUATORS: dict[str, ExpertEvaluator] = {
    "executive_assistant": ExecutiveAssistantEvaluator(),
    "logistics": LogisticsEvaluator(),
    "data_analysis": DataAnalysisEvaluator(),
    "risk_compliance": RiskComplianceEvaluator(),
    "strategic_planning": StrategicPlanningEvaluator(),
}


def run_evaluation(expert_name: str, predictions: list[dict], ground_truth: list[dict]) -> list[EvalResult]:
    evaluator = EVALUATORS.get(expert_name)
    if not evaluator:
        raise ValueError(f"No evaluator for expert: {expert_name}")
    results = evaluator.evaluate(predictions, ground_truth)
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        logger.info(f"eval.{r.metric_name}", score=round(r.score, 4), status=status)
    return results
