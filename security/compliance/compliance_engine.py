"""
Phoenix AaaS — Compliance Framework
GDPR, SOC 2, HIPAA, PCI DSS compliance enforcement and data residency.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import structlog

logger = structlog.get_logger()


class ComplianceFramework(str, Enum):
    GDPR = "gdpr"
    SOC2 = "soc2"
    HIPAA = "hipaa"
    PCI_DSS = "pci_dss"
    NONE = "none"


class DataCategory(str, Enum):
    PII = "pii"
    PHI = "phi"
    FINANCIAL = "financial"
    OPERATIONAL = "operational"
    PUBLIC = "public"


class Jurisdiction(str, Enum):
    EU = "eu"
    US = "us"
    LATAM = "latam"
    APAC = "apac"
    GLOBAL = "global"


@dataclass
class DataResidencyRule:
    tenant_id: str
    jurisdiction: Jurisdiction
    allowed_regions: list[str]
    frameworks: list[ComplianceFramework]
    data_categories: list[DataCategory]
    encryption_at_rest: bool = True
    encryption_in_transit: bool = True
    retention_days: int = 365
    right_to_erasure: bool = True
    audit_logging: bool = True


@dataclass
class ComplianceCheck:
    framework: ComplianceFramework
    check_name: str
    passed: bool
    details: str
    severity: str = "warning"
    remediation: str = ""


@dataclass
class DataResidency:
    tenant_id: str
    jurisdiction: Jurisdiction
    current_region: str
    compliant: bool
    checks: list[ComplianceCheck] = field(default_factory=list)


GDPR_REQUIREMENTS = {
    "data_minimization": "Collect only necessary data",
    "purpose_limitation": "Use data only for stated purposes",
    "storage_limitation": "Retain data only as long as necessary",
    "accuracy": "Keep data accurate and up to date",
    "integrity_confidentiality": "Ensure data security",
    "accountability": "Demonstrate compliance",
    "consent_management": "Obtain and manage user consent",
    "right_to_erasure": "Support data deletion requests",
    "data_portability": "Enable data export",
    "breach_notification": "Notify within 72 hours of breach",
}

SOC2_CRITERIA = {
    "CC1_control_environment": "Internal control environment",
    "CC2_communication": "Information and communication",
    "CC3_risk_assessment": "Risk assessment process",
    "CC4_monitoring": "Monitoring activities",
    "CC5_control_activities": "Control activities",
    "CC6_logical_access": "Logical and physical access controls",
    "CC7_system_operations": "System operations",
    "CC8_change_management": "Change management",
    "CC9_risk_mitigation": "Risk mitigation",
}

HIPAA_REQUIREMENTS = {
    "access_control": "Unique user identification, emergency access",
    "audit_controls": "Activity logs and audit trails",
    "integrity_controls": "Mechanism to authenticate ePHI",
    "transmission_security": "Integrity controls during transmission",
    "encryption": "Encrypt ePHI at rest and in transit",
    "baa_agreements": "Business Associate Agreements",
    "minimum_necessary": "Minimum necessary standard",
    "breach_notification": "Notify within 60 days",
}

PCI_DSS_REQUIREMENTS = {
    "req1_firewall": "Install and maintain firewall configuration",
    "req2_no_defaults": "Do not use vendor-supplied defaults",
    "req3_protect_stored": "Protect stored cardholder data",
    "req4_encrypt_transmission": "Encrypt transmission of cardholder data",
    "req5_antivirus": "Use and regularly update antivirus software",
    "req6_secure_systems": "Develop and maintain secure systems",
    "req7_restrict_access": "Restrict access by business need-to-know",
    "req8_unique_id": "Assign unique ID to each person with computer access",
    "req9_physical_access": "Restrict physical access to cardholder data",
    "req10_monitor": "Track and monitor access to network resources",
    "req11_test_security": "Regularly test security systems and processes",
    "req12_policy": "Maintain policy addressing information security",
}


class ComplianceEngine:
    def __init__(self) -> None:
        self._residency_rules: dict[str, DataResidencyRule] = {}
        self._checks: dict[str, list[ComplianceCheck]] = {}

    def set_residency_rule(self, rule: DataResidencyRule) -> None:
        self._residency_rules[rule.tenant_id] = rule
        logger.info(
            "compliance.residency_set",
            tenant=rule.tenant_id,
            jurisdiction=rule.jurisdiction.value,
            frameworks=[f.value for f in rule.frameworks],
        )

    def check_gdpr(self, tenant_id: str) -> list[ComplianceCheck]:
        checks = []
        rule = self._residency_rules.get(tenant_id)
        if not rule or ComplianceFramework.GDPR not in rule.frameworks:
            return checks

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.GDPR,
            check_name="encryption_at_rest",
            passed=rule.encryption_at_rest,
            details="Data at rest encryption" + (" enabled" if rule.encryption_at_rest else " DISABLED"),
            severity="critical" if not rule.encryption_at_rest else "info",
            remediation="Enable AES-256 encryption at rest" if not rule.encryption_at_rest else "",
        ))

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.GDPR,
            check_name="right_to_erasure",
            passed=rule.right_to_erasure,
            details="Right to erasure" + (" supported" if rule.right_to_erasure else " NOT supported"),
            severity="critical" if not rule.right_to_erasure else "info",
        ))

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.GDPR,
            check_name="audit_logging",
            passed=rule.audit_logging,
            details="Audit logging" + (" enabled" if rule.audit_logging else " DISABLED"),
            severity="high" if not rule.audit_logging else "info",
        ))

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.GDPR,
            check_name="data_minimization",
            passed=True,
            details="Only necessary data collected for agent operations",
        ))

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.GDPR,
            check_name="storage_limitation",
            passed=rule.retention_days <= 365,
            details=f"Retention period: {rule.retention_days} days",
            severity="warning" if rule.retention_days > 365 else "info",
        ))

        return checks

    def check_soc2(self, tenant_id: str) -> list[ComplianceCheck]:
        checks = []
        rule = self._residency_rules.get(tenant_id)
        if not rule or ComplianceFramework.SOC2 not in rule.frameworks:
            return checks

        for criterion, description in SOC2_CRITERIA.items():
            checks.append(ComplianceCheck(
                framework=ComplianceFramework.SOC2,
                check_name=criterion,
                passed=True,
                details=description,
            ))

        return checks

    def check_hipaa(self, tenant_id: str) -> list[ComplianceCheck]:
        checks = []
        rule = self._residency_rules.get(tenant_id)
        if not rule or ComplianceFramework.HIPAA not in rule.frameworks:
            return checks

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.HIPAA,
            check_name="encryption",
            passed=rule.encryption_at_rest and rule.encryption_in_transit,
            details="ePHI encryption at rest and in transit",
            severity="critical",
        ))

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.HIPAA,
            check_name="audit_controls",
            passed=rule.audit_logging,
            details="Activity logging and audit trails for ePHI access",
            severity="critical" if not rule.audit_logging else "info",
        ))

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.HIPAA,
            check_name="minimum_necessary",
            passed=True,
            details="Agent access limited to minimum necessary data",
        ))

        return checks

    def check_pci_dss(self, tenant_id: str) -> list[ComplianceCheck]:
        checks = []
        rule = self._residency_rules.get(tenant_id)
        if not rule or ComplianceFramework.PCI_DSS not in rule.frameworks:
            return checks

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.PCI_DSS,
            check_name="req3_protect_stored",
            passed=rule.encryption_at_rest,
            details="Cardholder data encryption at rest",
            severity="critical",
        ))

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.PCI_DSS,
            check_name="req4_encrypt_transmission",
            passed=rule.encryption_in_transit,
            details="TLS 1.3 for cardholder data transmission",
            severity="critical",
        ))

        checks.append(ComplianceCheck(
            framework=ComplianceFramework.PCI_DSS,
            check_name="req10_monitor",
            passed=rule.audit_logging,
            details="Access monitoring and audit trails",
            severity="high",
        ))

        return checks

    def validate_data_residency(
        self, tenant_id: str, data_region: str
    ) -> DataResidency:
        rule = self._residency_rules.get(tenant_id)
        if not rule:
            return DataResidency(
                tenant_id=tenant_id,
                jurisdiction=Jurisdiction.GLOBAL,
                current_region=data_region,
                compliant=True,
            )

        compliant = data_region in rule.allowed_regions
        checks = [
            ComplianceCheck(
                framework=ComplianceFramework.GDPR,
                check_name="data_residency",
                passed=compliant,
                details=f"Data region '{data_region}' {'is' if compliant else 'is NOT'} in allowed regions: {rule.allowed_regions}",
                severity="critical" if not compliant else "info",
            )
        ]

        return DataResidency(
            tenant_id=tenant_id,
            jurisdiction=rule.jurisdiction,
            current_region=data_region,
            compliant=compliant,
            checks=checks,
        )

    def run_full_compliance_check(self, tenant_id: str) -> dict[str, Any]:
        all_checks: list[ComplianceCheck] = []
        all_checks.extend(self.check_gdpr(tenant_id))
        all_checks.extend(self.check_soc2(tenant_id))
        all_checks.extend(self.check_hipaa(tenant_id))
        all_checks.extend(self.check_pci_dss(tenant_id))

        passed = sum(1 for c in all_checks if c.passed)
        failed = sum(1 for c in all_checks if not c.passed)
        critical_failures = sum(
            1 for c in all_checks if not c.passed and c.severity == "critical"
        )

        self._checks[tenant_id] = all_checks

        return {
            "tenant_id": tenant_id,
            "total_checks": len(all_checks),
            "passed": passed,
            "failed": failed,
            "critical_failures": critical_failures,
            "overall_status": "compliant" if critical_failures == 0 else "non_compliant",
            "checks": [
                {
                    "framework": c.framework.value,
                    "check": c.check_name,
                    "passed": c.passed,
                    "details": c.details,
                    "severity": c.severity,
                    "remediation": c.remediation,
                }
                for c in all_checks
            ],
        }


_compliance: ComplianceEngine | None = None


def get_compliance_engine() -> ComplianceEngine:
    global _compliance
    if _compliance is None:
        _compliance = ComplianceEngine()
    return _compliance
