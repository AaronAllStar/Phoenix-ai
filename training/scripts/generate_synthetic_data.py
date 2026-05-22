"""
Phoenix AaaS — Synthetic Dataset Generator
Generates bootstrapping datasets for all 5 expert domains.
"""
from __future__ import annotations

import argparse
import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import structlog

logger = structlog.get_logger()

# ---------------------------------------------------------------------------
# Executive Assistant
# ---------------------------------------------------------------------------

MEETING_TEMPLATES = [
    "Q{q} {department} Review with {attendees}",
    "Board Prep — {topic} Summary",
    "Vendor Negotiation — {vendor}",
    "Weekly {team} Standup",
    "1:1 with {person} — {topic}",
    "Client Presentation — {client}",
    "Budget Review — {department}",
    "Product Launch Planning — {product}",
]

EMAIL_TEMPLATES = [
    "Subject: Action Required — {topic}\n\nHi {name},\n\nFollowing up on our discussion about {topic}. {action}\n\nBest regards,\n{sender}",
    "Subject: {topic} — Update\n\nTeam,\n\nQuick update on {topic}: {status}. Next steps: {next_steps}.\n\nThanks,\n{sender}",
    "Subject: Re: {topic}\n\n{name},\n\n{response}\n\nPlease review by {deadline}.\n\nRegards,\n{sender}",
]

PRIORITIES = [
    {"task": "Prepare Q3 financial summary for board", "priority": "high", "deadline": "2025-07-15"},
    {"task": "Review vendor contracts expiring this month", "priority": "high", "deadline": "2025-07-10"},
    {"task": "Schedule team offsite planning meeting", "priority": "medium", "deadline": "2025-07-20"},
    {"task": "Draft investor update newsletter", "priority": "medium", "deadline": "2025-07-18"},
    {"task": "Approve marketing budget reallocation", "priority": "low", "deadline": "2025-07-25"},
]


def generate_executive_assistant(n: int) -> list[dict[str, str]]:
    data = []
    for _ in range(n):
        choice = random.choice(["meeting", "email", "priority"])
        if choice == "meeting":
            template = random.choice(MEETING_TEMPLATES)
            instruction = f"Genera minutas para esta reunión: {template.format(q=random.randint(1,4), department=random.choice(['Sales','Engineering','Finance','Operations']), attendees=random.randint(3,12), topic=random.choice(['Revenue','Growth','Product','Strategy']), vendor=random.choice(['LogiTrans','CloudMax','DataPro']), team=random.choice(['Leadership','Engineering','Sales']), person=random.choice(['Sarah','Michael','Ana']), client=random.choice(['Acme Corp','TechStart','GlobalCo']), product=random.choice(['Phoenix v2','Dashboard Pro','API Gateway']))}"
            output = json.dumps({"type": "minutes", "summary": "Meeting summary generated", "action_items": ["Review document A", "Schedule follow-up"], "attendees": random.randint(3, 12)})
        elif choice == "email":
            template = random.choice(EMAIL_TEMPLATES)
            instruction = f"Redacta un correo profesional sobre: {template.format(topic=random.choice(['budget','product launch','partnership','compliance']), name=random.choice(['John','Maria','David']), action=random.choice(['Please review the attached','Need your approval by Friday','Let me know your thoughts']), sender=random.choice(['CEO','CFO','COO']), status=random.choice(['on track','slight delay','ahead of schedule']), next_steps=random.choice(['finalize by Friday','review and approve','schedule meeting']), response=random.choice(['Agreed, proceeding','Need more data','Let us discuss']), deadline=random.choice(['Friday EOD','Monday morning','next week']))}"
            output = json.dumps({"type": "email", "subject": "Professional email", "body": "Email body generated", "tone": "professional"})
        else:
            instruction = f"Prioriza estas tareas para hoy: {json.dumps(random.sample(PRIORITIES, min(3, len(PRIORITIES))))}"
            output = json.dumps({"type": "priorities", "ranked_tasks": PRIORITIES[:3], "reasoning": "Based on deadline proximity and business impact"})
        data.append({"instruction": instruction, "output": output})
    return data


# ---------------------------------------------------------------------------
# Logistics
# ---------------------------------------------------------------------------

SKUS = [f"SKU-{random.randint(1000, 9999)}" for _ in range(50)]
WAREHOUSES = ["Central", "Norte", "Sur", "Este", "Oeste"]
CARRIERS = ["LogiTrans", "CargoMax", "RapidEnv", "SwiftShip"]


def generate_logistics(n: int) -> list[dict[str, str]]:
    data = []
    for _ in range(n):
        choice = random.choice(["inventory", "route", "demand", "shipment"])
        if choice == "inventory":
            sku = random.choice(SKUS)
            stock = random.randint(10, 500)
            reorder = random.randint(50, 200)
            instruction = f"Evalúa el estado de inventario: SKU={sku}, stock_actual={stock}, punto_reorden={reorder}, warehouse={random.choice(WAREHOUSES)}"
            output = json.dumps({"sku": sku, "status": "low" if stock < reorder else "ok", "recommendation": "Reorder immediately" if stock < reorder else "Stock sufficient", "quantity_to_order": max(0, reorder * 2 - stock)})
        elif choice == "route":
            instruction = f"Optimiza la ruta de envío desde {random.choice(WAREHOUSES)} hacia {random.randint(3, 8)} destinos con {random.randint(2, 5)} vehículos disponibles"
            output = json.dumps({"optimized_routes": 3, "total_distance_km": random.randint(200, 1500), "estimated_time_hours": random.randint(4, 24), "fuel_cost_estimate": random.randint(500, 3000)})
        elif choice == "demand":
            instruction = f"Predice la demanda para Q{random.randint(1,4)} del SKU {random.choice(SKUS)} dado un histórico de {random.randint(6,24)} meses con tendencia {'alcista' if random.random() > 0.5 else 'bajista'}"
            output = json.dumps({"forecast_units": random.randint(100, 2000), "confidence_interval": [random.randint(80, 150), random.randint(200, 3000)], "trend": random.choice(["increasing", "decreasing", "stable"]), "seasonality_factor": round(random.uniform(0.8, 1.3), 2)})
        else:
            instruction = f"Rastrea el envío {uuid.uuid4().hex[:8].upper()} desde {random.choice(WAREHOUSES)} con carrier {random.choice(CARRIERS)}"
            output = json.dumps({"status": random.choice(["in_transit", "delivered", "delayed"]), "eta_hours": random.randint(1, 48), "current_location": random.choice(WAREHOUSES), "exceptions": []})
        data.append({"instruction": instruction, "output": output})
    return data


# ---------------------------------------------------------------------------
# Data Analysis
# ---------------------------------------------------------------------------

def generate_data_analysis(n: int) -> list[dict[str, str]]:
    data = []
    for _ in range(n):
        choice = random.choice(["eda", "anomaly", "forecast", "kpi"])
        if choice == "eda":
            instruction = f"Realiza análisis exploratorio de un dataset con {random.randint(1000, 100000)} registros, {random.randint(5, 50)} columnas, incluyendo ventas, costos, y categorías de producto"
            output = json.dumps({"summary_stats": {"mean_sales": round(random.uniform(100, 1000), 2), "std_sales": round(random.uniform(10, 100), 2)}, "correlations": {"sales_costs": round(random.uniform(0.3, 0.9), 2)}, "missing_values": {"sales": 0, "costs": random.randint(0, 50)}, "recommendations": ["Investigate outlier cluster in Q3", "Consider log transform for costs"]})
        elif choice == "anomaly":
            instruction = f"Detecta anomalías en la serie temporal de {random.choice(['ventas','tráfico','transacciones'])} de los últimos {random.randint(30, 365)} días"
            output = json.dumps({"anomalies_detected": random.randint(1, 10), "anomaly_dates": ["2025-03-15", "2025-04-02"], "severity": random.choice(["low", "medium", "high"]), "method": "Isolation Forest + Z-score"})
        elif choice == "forecast":
            instruction = f"Pronostica {random.choice(['revenue','demand','churn'])} para los próximos {random.randint(3, 12)} meses usando datos históricos de {random.randint(12, 36)} meses"
            output = json.dumps({"forecast": [random.randint(10000, 100000) for _ in range(6)], "model": "Prophet + ARIMA ensemble", "mape": round(random.uniform(3, 15), 2), "confidence": round(random.uniform(0.7, 0.95), 2)})
        else:
            instruction = f"Genera un dashboard con KPIs para {random.choice(['CEO','CFO','COO','VP Sales'])} incluyendo métricas de {random.choice(['revenue','operations','customer','product'])}"
            output = json.dumps({"kpis": [{"name": "Revenue MRR", "value": f"${random.randint(100, 500)}K", "change": f"+{random.randint(1, 20)}%"}, {"name": "Active Users", "value": f"{random.randint(1000, 50000)}", "change": f"+{random.randint(1, 15)}%"}], "charts": ["line_trend", "bar_comparison", "pie_distribution"]})
        data.append({"instruction": instruction, "output": output})
    return data


# ---------------------------------------------------------------------------
# Risk & Compliance
# ---------------------------------------------------------------------------

def generate_risk_compliance(n: int) -> list[dict[str, str]]:
    data = []
    for _ in range(n):
        choice = random.choice(["fraud", "aml", "kyc", "regulatory"])
        if choice == "fraud":
            amount = random.randint(1000, 500000)
            instruction = f"Evalúa riesgo de fraude: transacción TX-{uuid.uuid4().hex[:6].upper()}, monto=${amount}, destino={random.choice(['cuenta nueva','cuenta extranjera','crypto wallet'])}, patrón={random.choice(['inusual','sin historial','frecuente'])}"
            output = json.dumps({"risk_level": random.choice(["low", "medium", "high", "critical"]), "risk_score": random.randint(10, 99), "factors": ["New account", "High amount", "Cross-border"], "recommendation": random.choice(["Approve", "Review manually", "Block and escalate"]), "escalation_flag": amount > 100000})
        elif choice == "aml":
            instruction = f"Verifica screening AML para cliente con nombre '{random.choice(['John Smith','Maria Garcia','Ahmed Hassan'])}', país={random.choice(['US','UK','Colombia','Panamá','Singapur'])}, PEP={random.choice(['sí','no'])}"
            output = json.dumps({"aml_status": random.choice(["clear", "potential_match", "match"]), "sanctions_check": "clear", "pep_status": random.choice(["not_pep", "pep", "associate_of_pep"]), "action_required": random.choice(["none", "enhanced_due_diligence", "suspicious_activity_report"])})
        elif choice == "kyc":
            instruction = f"Verifica completitud KYC para cliente con {random.randint(1, 5)} documentos proporcionados de {random.randint(3, 6)} requeridos"
            output = json.dumps({"completeness": f"{random.randint(30, 100)}%", "missing_documents": random.sample(["proof_of_address", "bank_statement", "tax_return", "business_license"], random.randint(0, 3)), "risk_rating": random.choice(["low", "medium", "high"]), "next_action": random.choice(["Request missing docs", "Proceed with verification", "Escalate to compliance"]})
        else:
            instruction = f"Evalúa cumplimiento regulatorio para operación en {random.choice(['financial services','healthcare','telecommunications'])} bajo regulación {random.choice(['GDPR','SOX','HIPAA','PCI DSS'])}"
            output = json.dumps({"compliance_status": random.choice(["compliant", "partial", "non_compliant"]), "gaps": random.sample(["data_retention", "access_controls", "encryption", "audit_logging", "consent_management"], random.randint(0, 3)), "remediation_priority": random.choice(["low", "medium", "high", "critical"])})
        data.append({"instruction": instruction, "output": output})
    return data


# ---------------------------------------------------------------------------
# Strategic Planning
# ---------------------------------------------------------------------------

def generate_strategic_planning(n: int) -> list[dict[str, str]]:
    data = []
    for _ in range(n):
        choice = random.choice(["scenario", "investment", "competitive", "plan"])
        if choice == "scenario":
            instruction = f"Analiza 3 escenarios para {'expandir operaciones a LATAM' if random.random() > 0.5 else 'lanzar nuevo producto'} con inversión base de ${random.randint(100, 5000)}K"
            output = json.dumps({"scenarios": [{"name": "optimistic", "roi": random.randint(20, 50), "probability": 0.25}, {"name": "base", "roi": random.randint(10, 25), "probability": 0.50}, {"name": "pessimistic", "roi": random.randint(-5, 10), "probability": 0.25}], "recommendation": "Proceed with phased approach"})
        elif choice == "investment":
            instruction = f"Evalúa oportunidad de inversión: {random.choice(['adquisición de LogiTrans','expansión planta Colombia','inversión en I+D'])}, monto=${random.randint(500, 10000)}K, horizonte={random.randint(1, 5)} años"
            output = json.dumps({"npv": random.randint(100, 5000), "irr": round(random.uniform(8, 35), 2), "payback_months": random.randint(12, 60), "risk_adjusted_return": round(random.uniform(5, 25), 2), "recommendation": random.choice(["Invest", "Defer", "Decline"])})
        elif choice == "competitive":
            instruction = f"Analiza posición competitiva en el mercado de {random.choice(['enterprise AI','supply chain software','business intelligence'])} contra {random.randint(3, 8)} competidores"
            output = json.dumps({"market_position": random.choice(["leader", "challenger", "niche", "follower"]), "competitive_advantages": ["Technology", "Customer base", "Price"], "threats": ["New entrant", "Substitute product"], "recommended_actions": ["Invest in R&D", "Strategic partnership"]})
        else:
            instruction = f"Crea plan estratégico a {random.choice(['1','3','5'])} años para empresa de {random.choice(['tecnología','logística','servicios financieros'])} con revenue actual de ${random.randint(1, 100)}M"
            output = json.dumps({"strategic_pillars": ["Growth", "Efficiency", "Innovation"], "year_1_revenue_target": f"${random.randint(2, 120)}M", "key_initiatives": ["Market expansion", "Product development", "Operational excellence"], "investment_required": f"${random.randint(500, 5000)}K"})
        data.append({"instruction": instruction, "output": output})
    return data


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

GENERATORS = {
    "executive_assistant": generate_executive_assistant,
    "logistics": generate_logistics,
    "data_analysis": generate_data_analysis,
    "risk_compliance": generate_risk_compliance,
    "strategic_planning": generate_strategic_planning,
}


def main():
    parser = argparse.ArgumentParser(description="Phoenix Synthetic Data Generator")
    parser.add_argument("--expert", choices=list(GENERATORS.keys()) + ["all"], default="all")
    parser.add_argument("--samples", type=int, default=1000)
    parser.add_argument("--output-dir", default="training/datasets")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    experts = list(GENERATORS.keys()) if args.expert == "all" else [args.expert]

    for expert in experts:
        logger.info("generating", expert=expert, samples=args.samples)
        data = GENERATORS[expert](args.samples)
        output_path = output_dir / f"{expert}.jsonl"
        with open(output_path, "w") as f:
            for entry in data:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        logger.info("generated", expert=expert, path=str(output_path), records=len(data))

    print(f"\nGenerated datasets for {len(experts)} experts in {output_dir}/")


if __name__ == "__main__":
    main()
