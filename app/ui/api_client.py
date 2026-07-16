"""Thin HTTP client for Streamlit ERP shell → FastAPI backend."""

from __future__ import annotations

import os
from typing import Any, Optional

import requests

API_BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


class APIError(Exception):
    def __init__(self, message: str, status_code: int = 0, payload: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


class SupplyNexusClient:
    def __init__(self, token: Optional[str] = None, base_url: str = API_BASE):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def request(self, method: str, path: str, timeout: int = 30, **kwargs) -> Any:
        url = f"{self.base_url}{path}"
        try:
            resp = requests.request(method, url, headers=self._headers(), timeout=timeout, **kwargs)
        except requests.RequestException as exc:
            raise APIError(f"API unreachable: {exc}") from exc

        try:
            data = resp.json()
        except Exception:
            data = {"message": resp.text}

        if resp.status_code >= 400:
            msg = data.get("detail") if isinstance(data, dict) else str(data)
            if isinstance(msg, list):
                msg = str(msg)
            if isinstance(data, dict) and data.get("message") and not msg:
                msg = data["message"]
            raise APIError(str(msg or f"HTTP {resp.status_code}"), resp.status_code, data)
        return data

    def login(self, email: str, password: str) -> dict:
        return self.request("POST", "/api/v1/auth/login", json={"email": email, "password": password})

    def me(self) -> dict:
        return self.request("GET", "/api/v1/auth/me")

    def products(self, **params) -> dict:
        return self.request("GET", "/api/v1/products", params=params)

    def create_product(self, payload: dict) -> dict:
        return self.request("POST", "/api/v1/products", json=payload)

    def warehouses(self) -> dict:
        return self.request("GET", "/api/v1/warehouses")

    def inventory(self, **params) -> dict:
        return self.request("GET", "/api/v1/inventory", params=params)

    def adjust_inventory(self, payload: dict) -> dict:
        return self.request("POST", "/api/v1/inventory/adjust", json=payload)

    def orders(self, **params) -> dict:
        return self.request("GET", "/api/v1/orders", params=params)

    def create_order(self, payload: dict) -> dict:
        return self.request("POST", "/api/v1/orders", json=payload)

    def allocate_order(self, order_id: int, warehouse_id: Optional[int] = None) -> dict:
        body = {"warehouse_id": warehouse_id}
        return self.request("POST", f"/api/v1/orders/{order_id}/allocate", json=body)

    def order_status(self, order_id: int, status: str) -> dict:
        return self.request("POST", f"/api/v1/orders/{order_id}/status/{status}")

    def shipments(self, **params) -> dict:
        return self.request("GET", "/api/v1/shipments", params=params)

    def create_shipment(self, payload: dict) -> dict:
        return self.request("POST", "/api/v1/shipments", json=payload)

    def shipment_status(self, shipment_id: int, payload: dict) -> dict:
        return self.request("POST", f"/api/v1/shipments/{shipment_id}/status", json=payload)

    def analytics(self) -> dict:
        return self.request("GET", "/api/v1/analytics/overview")

    def finance_summary(self) -> dict:
        return self.request("GET", "/api/v1/finance/summary")

    def transactions(self, **params) -> dict:
        return self.request("GET", "/api/v1/finance/transactions", params=params)

    def audit_logs(self, **params) -> dict:
        return self.request("GET", "/api/v1/audit/logs", params=params)

    def audit_verify(self) -> dict:
        return self.request("GET", "/api/v1/audit/verify")

    def notifications(self, unread_only: bool = False) -> dict:
        return self.request("GET", "/api/v1/notifications", params={"unread_only": unread_only})

    def ai(self, path: str, **params) -> dict:
        # LLM calls can take longer than normal API requests
        return self.request("GET", f"/api/v1/ai/{path}", params=params, timeout=90)

    def copilot(self, question: str) -> dict:
        return self.request(
            "POST",
            "/api/v1/ai/copilot",
            json={"question": question},
            timeout=90,
        )

    def ai_settings(self) -> dict:
        return self.request("GET", "/api/v1/ai/settings")

    def update_ai_settings(self, payload: dict) -> dict:
        return self.request("PUT", "/api/v1/ai/settings", json=payload)

    def test_ai_settings(self) -> dict:
        return self.request("POST", "/api/v1/ai/settings/test", timeout=90)

    def health(self) -> dict:
        return self.request("GET", "/health")