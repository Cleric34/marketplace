"""Build factual marketplace context from DB for LLM prompts.

This is NOT the AI — it only gathers ground-truth numbers so the LLM can reason.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models import (
    Order,
    OrderItem,
    Product,
    Shipment,
    User,
    VendorRating,
    Warehouse,
    WarehouseInventory,
)


def overview_metrics(db: Session) -> dict[str, Any]:
    order_count = db.query(func.count(Order.id)).scalar() or 0
    gmv = (
        db.query(func.coalesce(func.sum(Order.total_amount), 0))
        .filter(Order.status.notin_(["cancelled", "draft"]))
        .scalar()
        or 0
    )
    open_orders = (
        db.query(func.count(Order.id))
        .filter(Order.status.in_(["placed", "allocated", "shipped"]))
        .scalar()
        or 0
    )
    delayed = db.query(func.count(Shipment.id)).filter(Shipment.status == "delayed").scalar() or 0
    by_status = dict(db.query(Order.status, func.count(Order.id)).group_by(Order.status).all())
    return {
        "orders": int(order_count),
        "gmv": float(gmv),
        "open_orders": int(open_orders),
        "delayed_shipments": int(delayed),
        "orders_by_status": by_status,
        "products": int(db.query(func.count(Product.id)).scalar() or 0),
        "warehouses": int(db.query(func.count(Warehouse.id)).scalar() or 0),
        "shipments": int(db.query(func.count(Shipment.id)).scalar() or 0),
    }


def product_demand_rows(db: Session, product_id: Optional[int] = None, limit: int = 30) -> list[dict]:
    q = (
        db.query(
            OrderItem.product_id,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("qty"),
            func.count(OrderItem.id).label("lines"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status.notin_(["cancelled", "draft"]))
        .group_by(OrderItem.product_id)
    )
    if product_id:
        q = q.filter(OrderItem.product_id == product_id)
    rows = q.all()
    products = {p.id: p for p in db.query(Product).all()}
    out = []
    for pid, qty, lines in rows[:limit]:
        p = products.get(pid)
        if not p:
            continue
        on_hand = (
            db.query(func.coalesce(func.sum(WarehouseInventory.quantity_on_hand), 0))
            .filter(WarehouseInventory.product_id == pid)
            .scalar()
            or 0
        )
        reserved = (
            db.query(func.coalesce(func.sum(WarehouseInventory.quantity_reserved), 0))
            .filter(WarehouseInventory.product_id == pid)
            .scalar()
            or 0
        )
        out.append(
            {
                "product_id": pid,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "unit_price": p.unit_price,
                "reorder_point": p.reorder_point,
                "lead_time_days": p.lead_time_days,
                "historical_qty": int(qty or 0),
                "order_lines": int(lines or 0),
                "on_hand": int(on_hand),
                "reserved": int(reserved),
                "available": int(on_hand) - int(reserved),
            }
        )
    return out


def inventory_rows(db: Session, limit: int = 80) -> list[dict]:
    rows = (
        db.query(WarehouseInventory, Warehouse, Product)
        .join(Warehouse, Warehouse.id == WarehouseInventory.warehouse_id)
        .join(Product, Product.id == WarehouseInventory.product_id)
        .limit(limit)
        .all()
    )
    out = []
    for inv, wh, p in rows:
        out.append(
            {
                "warehouse_code": wh.code,
                "warehouse_region": wh.region,
                "warehouse_city": wh.city,
                "sku": p.sku,
                "product_name": p.name,
                "on_hand": inv.quantity_on_hand,
                "reserved": inv.quantity_reserved,
                "available": inv.available,
                "reorder_point": p.reorder_point,
                "lead_time_days": p.lead_time_days,
            }
        )
    return out


def vendor_rows(db: Session) -> list[dict]:
    vendors = db.query(User).filter(User.vendor_code.isnot(None)).all()
    out = []
    for v in vendors:
        ratings = db.query(VendorRating).filter(VendorRating.vendor_id == v.id).all()
        avg = (
            sum(r.score for r in ratings) / len(ratings)
            if ratings
            else float(v.avg_rating or 0)
        )
        lines = db.query(func.count(OrderItem.id)).filter(OrderItem.vendor_id == v.id).scalar() or 0
        out.append(
            {
                "vendor_id": v.id,
                "vendor_code": v.vendor_code,
                "name": v.full_name,
                "company": v.company_name,
                "on_time_rate": v.on_time_rate,
                "cancel_rate": v.cancel_rate,
                "avg_rating": round(float(avg), 2),
                "rating_count": len(ratings),
                "order_lines": int(lines),
                "tier": v.vendor_tier,
            }
        )
    return out


def order_context(db: Session, order_id: int) -> dict[str, Any]:
    order = (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.id == order_id)
        .first()
    )
    if not order:
        return {"error": f"Order {order_id} not found"}

    items = []
    for it in order.items:
        p = db.query(Product).filter(Product.id == it.product_id).first()
        items.append(
            {
                "product_id": it.product_id,
                "sku": p.sku if p else None,
                "name": p.name if p else None,
                "vendor_id": it.vendor_id,
                "quantity": it.quantity,
                "unit_price": it.unit_price,
                "line_total": it.line_total,
            }
        )

    warehouses = []
    for wh in db.query(Warehouse).filter(Warehouse.is_active.is_(True)).all():
        coverage = []
        for it in order.items:
            inv = (
                db.query(WarehouseInventory)
                .filter(
                    WarehouseInventory.warehouse_id == wh.id,
                    WarehouseInventory.product_id == it.product_id,
                )
                .first()
            )
            available = inv.available if inv else 0
            coverage.append(
                {
                    "product_id": it.product_id,
                    "needed": it.quantity,
                    "available": available,
                    "can_fulfill": available >= it.quantity,
                }
            )
        warehouses.append(
            {
                "warehouse_id": wh.id,
                "code": wh.code,
                "name": wh.name,
                "region": wh.region,
                "city": wh.city,
                "coverage": coverage,
            }
        )

    return {
        "order": {
            "id": order.id,
            "order_number": order.order_number,
            "status": order.status,
            "priority": order.priority,
            "total_amount": order.total_amount,
            "shipping_city": order.shipping_city,
            "shipping_region": order.shipping_region,
            "warehouse_id": order.warehouse_id,
            "items": items,
        },
        "warehouses": warehouses,
    }


def recent_orders(db: Session, limit: int = 25) -> list[dict]:
    rows = db.query(Order).order_by(Order.id.desc()).limit(limit).all()
    return [
        {
            "id": o.id,
            "order_number": o.order_number,
            "buyer_id": o.buyer_id,
            "status": o.status,
            "priority": o.priority,
            "total_amount": o.total_amount,
            "shipping_region": o.shipping_region,
        }
        for o in rows
    ]


def build_context_for_task(
    db: Session,
    task: str,
    *,
    product_id: Optional[int] = None,
    order_id: Optional[int] = None,
    horizon_days: int = 7,
) -> dict[str, Any]:
    task = (task or "").lower()
    ctx: dict[str, Any] = {
        "platform": "SupplyNexus",
        "task": task,
        "overview": overview_metrics(db),
    }

    if task in {"demand_forecast", "low_stock", "inventory_rebalance", "business_insights", "nl_copilot"}:
        ctx["products_demand"] = product_demand_rows(db, product_id=product_id)
        ctx["inventory"] = inventory_rows(db)
        ctx["horizon_days"] = horizon_days

    if task in {"vendor_scoring", "business_insights", "nl_copilot", "fraud_signals"}:
        ctx["vendors"] = vendor_rows(db)

    if task in {"fraud_signals", "business_insights", "nl_copilot"}:
        ctx["recent_orders"] = recent_orders(db)

    if task in {"warehouse_recommendation", "shipment_optimization"} and order_id:
        ctx["order_focus"] = order_context(db, order_id)

    if task == "connection_test":
        ctx["note"] = "Minimal context for connectivity verification"

    return ctx
