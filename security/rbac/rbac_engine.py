"""
Phoenix AaaS — Role-Based Access Control Engine
Granular permissions for executive summaries, flow configuration, and audit.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import structlog

logger = structlog.get_logger()


class Permission(str, Enum):
    # Executive summary access
    VIEW_EXECUTIVE_SUMMARIES = "view_executive_summaries"
    VIEW_OWN_SUMMARIES = "view_own_summaries"
    
    # Logistics
    VIEW_LOGISTICS_DATA = "view_logistics_data"
    MODIFY_LOGISTICS_CONFIG = "modify_logistics_config"
    
    # Data analysis
    VIEW_DASHBOARDS = "view_dashboards"
    CREATE_DASHBOARDS = "create_dashboards"
    EXPORT_DATA = "export_data"
    
    # Risk & compliance
    VIEW_RISK_REPORTS = "view_risk_reports"
    APPROVE_RISK_DECISIONS = "approve_risk_decisions"
    VIEW_COMPLIANCE_STATUS = "view_compliance_status"
    
    # Strategy
    VIEW_STRATEGY_SCENARIOS = "view_strategy_scenarios"
    CREATE_SCENARIOS = "create_scenarios"
    
    # Agent builder
    VIEW_FLOWS = "view_flows"
    CREATE_FLOWS = "create_flows"
    EDIT_FLOWS = "edit_flows"
    DELETE_FLOWS = "delete_flows"
    RUN_FLOWS = "run_flows"
    
    # Administration
    MANAGE_USERS = "manage_users"
    MANAGE_TENANTS = "manage_tenants"
    VIEW_AUDIT_LOGS = "view_audit_logs"
    CONFIGURE_GUARDRAILS = "configure_guardrails"
    MANAGE_API_KEYS = "manage_api_keys"
    
    # System
    SYSTEM_ADMIN = "system_admin"


@dataclass
class Role:
    name: str
    permissions: set[Permission] = field(default_factory=set)
    description: str = ""


DEFAULT_ROLES: dict[str, Role] = {
    "viewer": Role(
        name="viewer",
        description="Read-only access to dashboards and summaries",
        permissions={
            Permission.VIEW_OWN_SUMMARIES,
            Permission.VIEW_DASHBOARDS,
            Permission.VIEW_LOGISTICS_DATA,
            Permission.VIEW_RISK_REPORTS,
            Permission.VIEW_FLOWS,
        },
    ),
    "analyst": Role(
        name="analyst",
        description="Can create dashboards, export data, and run scenarios",
        permissions={
            Permission.VIEW_OWN_SUMMARIES,
            Permission.VIEW_EXECUTIVE_SUMMARIES,
            Permission.VIEW_DASHBOARDS,
            Permission.CREATE_DASHBOARDS,
            Permission.EXPORT_DATA,
            Permission.VIEW_LOGISTICS_DATA,
            Permission.VIEW_RISK_REPORTS,
            Permission.VIEW_COMPLIANCE_STATUS,
            Permission.VIEW_STRATEGY_SCENARIOS,
            Permission.CREATE_SCENARIOS,
            Permission.VIEW_FLOWS,
        },
    ),
    "manager": Role(
        name="manager",
        description="Can configure flows, approve risk decisions, and manage team access",
        permissions={
            Permission.VIEW_EXECUTIVE_SUMMARIES,
            Permission.VIEW_DASHBOARDS,
            Permission.CREATE_DASHBOARDS,
            Permission.EXPORT_DATA,
            Permission.VIEW_LOGISTICS_DATA,
            Permission.MODIFY_LOGISTICS_CONFIG,
            Permission.VIEW_RISK_REPORTS,
            Permission.APPROVE_RISK_DECISIONS,
            Permission.VIEW_COMPLIANCE_STATUS,
            Permission.VIEW_STRATEGY_SCENARIOS,
            Permission.CREATE_SCENARIOS,
            Permission.VIEW_FLOWS,
            Permission.CREATE_FLOWS,
            Permission.EDIT_FLOWS,
            Permission.RUN_FLOWS,
        },
    ),
    "admin": Role(
        name="admin",
        description="Full tenant administration including user and guardrail management",
        permissions=set(Permission) - {Permission.SYSTEM_ADMIN},
    ),
    "system_admin": Role(
        name="system_admin",
        description="Full system access including cross-tenant operations",
        permissions=set(Permission),
    ),
}


@dataclass
class User:
    user_id: str
    tenant_id: str
    roles: list[str]
    email: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class RBACEngine:
    def __init__(self) -> None:
        self._roles: dict[str, Role] = dict(DEFAULT_ROLES)
        self._users: dict[str, User] = {}

    def add_role(self, role: Role) -> None:
        self._roles[role.name] = role

    def register_user(self, user: User) -> None:
        self._users[user.user_id] = user

    def get_user_permissions(self, user_id: str) -> set[Permission]:
        user = self._users.get(user_id)
        if not user:
            return set()
        permissions: set[Permission] = set()
        for role_name in user.roles:
            role = self._roles.get(role_name)
            if role:
                permissions |= role.permissions
        return permissions

    def check_permission(self, user_id: str, permission: Permission) -> bool:
        perms = self.get_user_permissions(user_id)
        if Permission.SYSTEM_ADMIN in perms:
            return True
        return permission in perms

    def check_tenant_access(self, user_id: str, tenant_id: str) -> bool:
        user = self._users.get(user_id)
        if not user:
            return False
        if Permission.SYSTEM_ADMIN in self.get_user_permissions(user_id):
            return True
        return user.tenant_id == tenant_id

    def authorize(
        self, user_id: str, permission: Permission, tenant_id: str | None = None
    ) -> tuple[bool, str]:
        if not self.check_permission(user_id, permission):
            logger.warning("rbac.denied", user=user_id, permission=permission.value)
            return False, f"Permission denied: {permission.value}"

        if tenant_id and not self.check_tenant_access(user_id, tenant_id):
            logger.warning("rbac.tenant_denied", user=user_id, tenant=tenant_id)
            return False, f"Access denied to tenant: {tenant_id}"

        return True, "OK"


_rbac: RBACEngine | None = None


def get_rbac_engine() -> RBACEngine:
    global _rbac
    if _rbac is None:
        _rbac = RBACEngine()
    return _rbac
