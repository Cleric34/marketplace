"""Shipment creation, tracking, and optimization heuristics."""

from __future__ import annotations

import json
import secrets
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.core.audit import write_audit
from app.models import Notification, Order, Shipment, ShipmentEvent, User
from app.services.orders import advance_order_status


def _shipment_number() -> str:
    return f"SHP-{secrets.token_hex(4).upper()}"


def estimate_shipment(order: Order, capacity_kg: float = 1000.0) -> dict:
    """Lightweight shipment optimization heuristic (demo-impressive, deterministic)."""
    units = sum(i.quantity for i in order.items)
    weight_kg = units * 2.5  # assumed unit weight
    distance_factor = 1.0
    if order.priority == "rush":
        distance_factor = 1.35
    elif order.priority == "critical":
        distance_factor = 1.6
    base_cost = 250 + (weight_kg * 4.5) + (len(order.items) * 30)
    cost = round(base_cost * distance_factor, 2)
    eta = max(6.0, 36.0 - (10 if order.priority != "normal" else 0) + (weight_kg / 100))
    utilization = min(1.0, weight_kg / capacity_kg) if capacity_kg else 1.0
    return {
        "estimated_cost": cost,
        "eta_hours": round(eta, 1),
        "weight_kg": round(weight_kg, 2),
        "capacity_utilization": round(utilization, 3),
        "recommendation": (
            "Use express lane" if order.priority in {"rush", "critical"} else "Standard multi-stop route"
        ),
    }


def create_shipment(
    db: Session,
    *,
    order_id: int,
    logistics_user_id: Optional[int],
    vehicle_name: str,
    vehicle_no: str,
    capacity_kg: float,
    actor_id: int,
    ip: str = "",
) -> Shipment:
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in {"allocated", "shipped"}:
        raise HTTPException(status_code=400, detail="Order must be allocated before shipment")

    if logistics_user_id:
        user = db.query(User).filter(User.id == logistics_user_id, User.is_active.is_(True)).first()
        if not user:
            raise HTTPException(status_code=404, detail="Logistics user not found")

    estimate = estimate_shipment(order, capacity_kg)
    shipment = Shipment(
        shipment_number=_shipment_number(),
        order_id=order.id,
        logistics_user_id=logistics_user_id,
        status="assigned" if logistics_user_id else "pending",
        vehicle_name=vehicle_name,
        vehicle_no=vehicle_no,
        capacity_kg=capacity_kg,
        estimated_cost=estimate["estimated_cost"],
        eta_hours=estimate["eta_hours"],
        route_meta=json.dumps(estimate),
    )
    db.add(shipment)
    db.flush()
    db.add(
        ShipmentEvent(
            shipment_id=shipment.id,
            status=shipment.status,
            note="Shipment created",
            location=order.shipping_city or "Origin hub",
        )
    )
    write_audit(
        db,
        actor_id=actor_id,
        action="shipment.create",
        resource_type="shipment",
        resource_id=str(shipment.id),
        after={
            "shipment_number": shipment.shipment_number,
            "order_id": order.id,
            "estimate": estimate,
        },
        ip_address=ip,
    )
    db.add(
        Notification(
            user_id=order.buyer_id,
            title="Shipment created",
            body=f"{shipment.shipment_number} for {order.order_number} · ETA {shipment.eta_hours}h",
            category="shipment",
        )
    )
    db.commit()
    return (
        db.query(Shipment)
        .options(joinedload(Shipment.events))
        .filter(Shipment.id == shipment.id)
        .first()
    )


def update_shipment_status(
    db: Session,
    shipment_id: int,
    status: str,
    note: str,
    location: str,
    *,
    actor_id: int,
    ip: str = "",
) -> Shipment:
    shipment = (
        db.query(Shipment)
        .options(joinedload(Shipment.events), joinedload(Shipment.order))
        .filter(Shipment.id == shipment_id)
        .first()
    )
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")

    before = {"status": shipment.status}
    shipment.status = status
    db.add(
        ShipmentEvent(
            shipment_id=shipment.id,
            status=status,
            note=note,
            location=location,
        )
    )
    write_audit(
        db,
        actor_id=actor_id,
        action="shipment.status",
        resource_type="shipment",
        resource_id=str(shipment.id),
        before=before,
        after={"status": status, "location": location},
        ip_address=ip,
    )

    # Sync order lifecycle
    if status == "in_transit" and shipment.order.status == "allocated":
        advance_order_status(db, shipment.order_id, "shipped", actor_id=actor_id, ip=ip)
    elif status == "delivered" and shipment.order.status in {"allocated", "shipped"}:
        # ensure shipped first if needed
        if shipment.order.status == "allocated":
            advance_order_status(db, shipment.order_id, "shipped", actor_id=actor_id, ip=ip)
        advance_order_status(db, shipment.order_id, "delivered", actor_id=actor_id, ip=ip)
    else:
        db.commit()

    return (
        db.query(Shipment)
        .options(joinedload(Shipment.events))
        .filter(Shipment.id == shipment_id)
        .first()
    )
