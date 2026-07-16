"""Order lifecycle and warehouse allocation services."""

from __future__ import annotations

import secrets
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.audit import write_audit
from app.models import (
    Notification,
    Order,
    OrderItem,
    Product,
    Transaction,
    Warehouse,
    WarehouseInventory,
)
from app.schemas.marketplace import OrderCreate


ORDER_TRANSITIONS = {
    "draft": {"placed", "cancelled"},
    "placed": {"allocated", "cancelled"},
    "allocated": {"shipped", "cancelled"},
    "shipped": {"delivered", "cancelled"},
    "delivered": {"closed"},
    "closed": set(),
    "cancelled": set(),
}


def _order_number() -> str:
    return f"PO-{secrets.token_hex(4).upper()}"


def create_order(db: Session, buyer_id: int, payload: OrderCreate, *, actor_id: int, ip: str = "") -> Order:
    if not payload.items:
        raise HTTPException(status_code=400, detail="Order requires at least one item")

    order = Order(
        order_number=_order_number(),
        buyer_id=buyer_id,
        status="placed",
        shipping_city=payload.shipping_city,
        shipping_region=payload.shipping_region,
        notes=payload.notes,
        priority=payload.priority,
    )
    db.add(order)
    db.flush()

    total = 0.0
    for item in payload.items:
        product = db.query(Product).filter(Product.id == item.product_id, Product.is_active.is_(True)).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")
        if item.quantity <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be positive")
        line_total = round(product.unit_price * item.quantity, 2)
        total += line_total
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                vendor_id=product.vendor_id,
                quantity=item.quantity,
                unit_price=product.unit_price,
                line_total=line_total,
            )
        )

    order.total_amount = round(total, 2)
    db.add(
        Transaction(
            order_id=order.id,
            txn_type="sale",
            amount=order.total_amount,
            status="pending",
            reference=order.order_number,
        )
    )
    db.add(
        Notification(
            user_id=buyer_id,
            title="Order placed",
            body=f"Order {order.order_number} placed for ₹{order.total_amount:.2f}",
            category="order",
        )
    )
    write_audit(
        db,
        actor_id=actor_id,
        action="order.create",
        resource_type="order",
        resource_id=str(order.id),
        after={"order_number": order.order_number, "total": order.total_amount, "priority": order.priority},
        ip_address=ip,
    )
    db.commit()
    return (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.id == order.id)
        .first()
    )


def recommend_warehouse(db: Session, order: Order) -> Warehouse:
    """Score warehouses by available stock coverage for order items."""
    warehouses = db.query(Warehouse).filter(Warehouse.is_active.is_(True)).all()
    if not warehouses:
        raise HTTPException(status_code=400, detail="No active warehouses configured")

    best: Optional[Warehouse] = None
    best_score = -1.0
    for wh in warehouses:
        score = 0.0
        for item in order.items:
            inv = (
                db.query(WarehouseInventory)
                .filter(
                    WarehouseInventory.warehouse_id == wh.id,
                    WarehouseInventory.product_id == item.product_id,
                )
                .first()
            )
            available = inv.available if inv else 0
            coverage = min(1.0, available / item.quantity) if item.quantity else 0
            score += coverage * item.line_total
            # Prefer same region soft match
            if order.shipping_region and wh.region.lower() == order.shipping_region.lower():
                score += 50
        if score > best_score:
            best_score = score
            best = wh
    assert best is not None
    return best


def allocate_order(
    db: Session,
    order_id: int,
    warehouse_id: Optional[int],
    *,
    actor_id: int,
    ip: str = "",
) -> Order:
    order = (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != "placed":
        raise HTTPException(status_code=400, detail=f"Cannot allocate order in status {order.status}")

    warehouse = None
    if warehouse_id:
        warehouse = db.query(Warehouse).filter(Warehouse.id == warehouse_id, Warehouse.is_active.is_(True)).first()
        if not warehouse:
            raise HTTPException(status_code=404, detail="Warehouse not found")
    else:
        warehouse = recommend_warehouse(db, order)

    # Reserve inventory transactionally
    for item in order.items:
        inv = (
            db.query(WarehouseInventory)
            .filter(
                WarehouseInventory.warehouse_id == warehouse.id,
                WarehouseInventory.product_id == item.product_id,
            )
            .with_for_update()
            .first()
        )
        if not inv or inv.available < item.quantity:
            available = inv.available if inv else 0
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Insufficient stock for product {item.product_id} at {warehouse.code}: "
                    f"need {item.quantity}, available {available}"
                ),
            )
        inv.quantity_reserved += item.quantity

    before = {"status": order.status, "warehouse_id": order.warehouse_id}
    order.status = "allocated"
    order.warehouse_id = warehouse.id
    write_audit(
        db,
        actor_id=actor_id,
        action="order.allocate",
        resource_type="order",
        resource_id=str(order.id),
        before=before,
        after={"status": order.status, "warehouse_id": warehouse.id, "warehouse_code": warehouse.code},
        ip_address=ip,
    )
    db.add(
        Notification(
            user_id=order.buyer_id,
            title="Order allocated",
            body=f"{order.order_number} allocated to warehouse {warehouse.code}",
            category="order",
        )
    )
    db.commit()
    return (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.id == order.id)
        .first()
    )


def advance_order_status(
    db: Session,
    order_id: int,
    new_status: str,
    *,
    actor_id: int,
    ip: str = "",
) -> Order:
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    allowed = ORDER_TRANSITIONS.get(order.status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Illegal transition {order.status} → {new_status}",
        )

    before = {"status": order.status}
    # On ship: convert reserved → on_hand decrement
    if new_status == "shipped" and order.warehouse_id:
        for item in order.items:
            inv = (
                db.query(WarehouseInventory)
                .filter(
                    WarehouseInventory.warehouse_id == order.warehouse_id,
                    WarehouseInventory.product_id == item.product_id,
                )
                .with_for_update()
                .first()
            )
            if inv:
                inv.quantity_reserved = max(0, inv.quantity_reserved - item.quantity)
                inv.quantity_on_hand = max(0, inv.quantity_on_hand - item.quantity)

    if new_status == "delivered":
        for txn in db.query(Transaction).filter(Transaction.order_id == order.id).all():
            txn.status = "completed"

    if new_status == "cancelled" and order.status == "allocated" and order.warehouse_id:
        for item in order.items:
            inv = (
                db.query(WarehouseInventory)
                .filter(
                    WarehouseInventory.warehouse_id == order.warehouse_id,
                    WarehouseInventory.product_id == item.product_id,
                )
                .with_for_update()
                .first()
            )
            if inv:
                inv.quantity_reserved = max(0, inv.quantity_reserved - item.quantity)

    order.status = new_status
    write_audit(
        db,
        actor_id=actor_id,
        action=f"order.{new_status}",
        resource_type="order",
        resource_id=str(order.id),
        before=before,
        after={"status": new_status},
        ip_address=ip,
    )
    db.commit()
    return order
