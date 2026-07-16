"""Hierarchical Role-Based Access Control definitions."""

from __future__ import annotations

# Permission codes used across the API
PERMISSIONS: dict[str, str] = {
    "user:manage": "Create/update users and roles",
    "product:read": "View products catalog",
    "product:write": "Create/update products",
    "inventory:read": "View warehouse inventory",
    "inventory:write": "Adjust inventory levels",
    "order:create": "Create purchase orders",
    "order:read": "View orders",
    "order:manage": "Allocate/cancel/advance orders",
    "shipment:read": "View shipments",
    "shipment:write": "Create/update shipments",
    "finance:read": "View financial transactions",
    "finance:write": "Post financial transactions",
    "analytics:read": "View analytics dashboards",
    "audit:read": "View immutable audit logs",
    "ai:query": "Use AI recommendation services",
    "ai:configure": "Configure AI provider, model, and BYOK API key",
    "notification:read": "Read own notifications",
    "warehouse:manage": "Manage warehouses",
    "vendor:rate": "Rate vendors",
}

# Role hierarchy levels (higher = more privileged)
ROLE_LEVELS: dict[str, int] = {
    "buyer": 10,
    "vendor": 20,
    "logistics": 30,
    "warehouse_manager": 40,
    "finance": 50,
    "admin": 90,
    "super_admin": 100,
}

# Permissions granted per role (additive via inheritance in seed)
ROLE_PERMISSIONS: dict[str, list[str]] = {
    "buyer": [
        "product:read",
        "order:create",
        "order:read",
        "shipment:read",
        "analytics:read",
        "ai:query",
        "notification:read",
        "vendor:rate",
    ],
    "vendor": [
        "product:read",
        "product:write",
        "order:read",
        "inventory:read",
        "analytics:read",
        "ai:query",
        "notification:read",
    ],
    "logistics": [
        "order:read",
        "shipment:read",
        "shipment:write",
        "analytics:read",
        "ai:query",
        "notification:read",
    ],
    "warehouse_manager": [
        "product:read",
        "inventory:read",
        "inventory:write",
        "order:read",
        "order:manage",
        "warehouse:manage",
        "shipment:read",
        "analytics:read",
        "ai:query",
        "notification:read",
    ],
    "finance": [
        "order:read",
        "finance:read",
        "finance:write",
        "analytics:read",
        "ai:query",
        "notification:read",
    ],
    "admin": [
        "user:manage",
        "product:read",
        "product:write",
        "inventory:read",
        "inventory:write",
        "order:create",
        "order:read",
        "order:manage",
        "shipment:read",
        "shipment:write",
        "finance:read",
        "finance:write",
        "analytics:read",
        "audit:read",
        "ai:query",
        "ai:configure",
        "notification:read",
        "warehouse:manage",
        "vendor:rate",
    ],
    "super_admin": list(PERMISSIONS.keys()),
}


def role_has_permission(role_name: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role_name, [])