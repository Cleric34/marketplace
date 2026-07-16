#!/usr/bin/env python3
"""End-to-end smoke test against a running API (or TestClient)."""

from __future__ import annotations

import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient

from app.database import Base, engine, SessionLocal
from app.main import app
from scripts.seed import seed


def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    # clear any leftover
    seed()


def main() -> int:
    reset_db()
    client = TestClient(app)

    # health
    r = client.get("/health")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ok"

    # bad login
    r = client.post("/api/v1/auth/login", json={"email": "buyer@acme.com", "password": "wrongpass1"})
    assert r.status_code == 401

    # buyer login
    r = client.post("/api/v1/auth/login", json={"email": "buyer@acme.com", "password": "Demo@12345"})
    assert r.status_code == 200, r.text
    buyer_token = r.json()["access_token"]
    bh = {"Authorization": f"Bearer {buyer_token}"}

    # list products
    r = client.get("/api/v1/products", headers=bh)
    assert r.status_code == 200, r.text
    products = r.json()["data"]
    assert len(products) >= 2

    # place order
    items = [
        {"product_id": products[0]["id"], "quantity": 3},
        {"product_id": products[1]["id"], "quantity": 2},
    ]
    r = client.post(
        "/api/v1/orders",
        headers=bh,
        json={
            "items": items,
            "shipping_city": "Chennai",
            "shipping_region": "South",
            "priority": "rush",
            "notes": "smoke test",
        },
    )
    assert r.status_code == 200, r.text
    order = r.json()["data"]
    order_id = order["id"]
    assert order["status"] == "placed"

    # buyer cannot allocate
    r = client.post(f"/api/v1/orders/{order_id}/allocate", headers=bh, json={})
    assert r.status_code == 403

    # warehouse login + allocate
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "warehouse@supplynexus.com", "password": "Demo@12345"},
    )
    wh_token = r.json()["access_token"]
    wh = {"Authorization": f"Bearer {wh_token}"}
    r = client.post(f"/api/v1/orders/{order_id}/allocate", headers=wh, json={})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["status"] == "allocated"
    assert r.json()["data"]["warehouse_id"] is not None

    # logistics shipment
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "logistics@fastmove.com", "password": "Demo@12345"},
    )
    lg_token = r.json()["access_token"]
    lg = {"Authorization": f"Bearer {lg_token}"}
    r = client.post(
        "/api/v1/shipments",
        headers=lg,
        json={
            "order_id": order_id,
            "vehicle_name": "Tata 407",
            "vehicle_no": "TN-99-ZZ-9999",
            "capacity_kg": 2500,
        },
    )
    assert r.status_code == 200, r.text
    shipment_id = r.json()["data"]["id"]

    r = client.post(
        f"/api/v1/shipments/{shipment_id}/status",
        headers=lg,
        json={"status": "in_transit", "location": "Chennai hub", "note": "departed"},
    )
    assert r.status_code == 200, r.text

    r = client.post(
        f"/api/v1/shipments/{shipment_id}/status",
        headers=lg,
        json={"status": "delivered", "location": "Customer dock", "note": "signed"},
    )
    assert r.status_code == 200, r.text

    # AI requires BYOK key — without key must fail clearly (not fake success)
    r = client.get("/api/v1/ai/settings", headers=wh)
    assert r.status_code == 200, r.text
    assert "provider" in r.json()["data"]

    r = client.get("/api/v1/ai/insights", headers=wh)
    assert r.status_code == 400, r.text  # no API key configured

    r = client.post("/api/v1/ai/copilot", headers=wh, json={"question": "show vendor scores"})
    assert r.status_code == 400, r.text

    # audit verify as admin
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@supplynexus.com", "password": "Demo@12345"},
    )
    ad = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.get("/api/v1/audit/verify", headers=ad)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["valid"] is True

    # Admin can configure AI settings (without calling external LLM)
    r = client.put(
        "/api/v1/ai/settings",
        headers=ad,
        json={
            "provider": "openai",
            "model": "gpt-4o-mini",
            "temperature": 0.2,
            "enabled": True,
            "clear_api_key": True,
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["data"]["provider"] == "openai"
    assert r.json()["data"]["api_key_set"] is False

    # IDOR: other buyer cannot read order
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "buyer2@globex.com", "password": "Demo@12345"},
    )
    b2 = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.get(f"/api/v1/orders/{order_id}", headers=b2)
    assert r.status_code == 403, r.text

    print("SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as e:
        print("SMOKE TEST FAILED:", e)
        raise
