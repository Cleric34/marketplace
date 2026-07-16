"""Order lifecycle API."""

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session, joinedload

from app.core.deps import CurrentUser, require_permissions
from app.core.responses import ok, paginate
from app.database import get_db
from app.models import Order
from app.schemas.marketplace import AllocateOrderIn, OrderCreate, OrderOut
from app.services.orders import advance_order_status, allocate_order, create_order

router = APIRouter(prefix="/orders", tags=["Orders"])


def _serialize(order: Order) -> dict:
    return OrderOut.model_validate(order).model_dump()


@router.post("")
def place_order(
    payload: OrderCreate,
    request: Request,
    current: Annotated[CurrentUser, Depends(require_permissions("order:create"))],
    db: Session = Depends(get_db),
):
    order = create_order(
        db,
        buyer_id=current.id,
        payload=payload,
        actor_id=current.id,
        ip=request.client.host if request.client else "",
    )
    return ok(_serialize(order), message="order placed")


@router.get("")
def list_orders(
    current: Annotated[CurrentUser, Depends(require_permissions("order:read"))],
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
):
    query = db.query(Order).options(joinedload(Order.items))
    # Scope: buyers see own; vendors see orders containing their products; elevated see all
    if current.has_any_role("super_admin", "admin", "warehouse_manager", "finance", "logistics"):
        pass
    elif current.has_any_role("buyer"):
        query = query.filter(Order.buyer_id == current.id)
    elif current.has_any_role("vendor"):
        from app.models import OrderItem

        query = (
            query.join(OrderItem, OrderItem.order_id == Order.id)
            .filter(OrderItem.vendor_id == current.id)
            .distinct()
        )
    else:
        query = query.filter(Order.buyer_id == current.id)

    if status_filter:
        query = query.filter(Order.status == status_filter)

    total = query.count()
    rows = query.order_by(Order.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginate([_serialize(r) for r in rows], total, page, page_size)


@router.get("/{order_id}")
def get_order(
    order_id: int,
    current: Annotated[CurrentUser, Depends(require_permissions("order:read"))],
    db: Session = Depends(get_db),
):
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if not _can_view(current, order, db):
        raise HTTPException(status_code=403, detail="Forbidden")
    return ok(_serialize(order))


@router.post("/{order_id}/allocate")
def allocate(
    order_id: int,
    payload: AllocateOrderIn,
    request: Request,
    current: Annotated[CurrentUser, Depends(require_permissions("order:manage"))],
    db: Session = Depends(get_db),
):
    order = allocate_order(
        db,
        order_id,
        payload.warehouse_id,
        actor_id=current.id,
        ip=request.client.host if request.client else "",
    )
    return ok(_serialize(order), message="order allocated")


@router.post("/{order_id}/status/{new_status}")
def set_status(
    order_id: int,
    new_status: str,
    request: Request,
    current: Annotated[CurrentUser, Depends(require_permissions("order:manage"))],
    db: Session = Depends(get_db),
):
    order = advance_order_status(
        db,
        order_id,
        new_status,
        actor_id=current.id,
        ip=request.client.host if request.client else "",
    )
    return ok(_serialize(order), message=f"status → {new_status}")


def _can_view(current: CurrentUser, order: Order, db: Session) -> bool:
    if current.has_any_role("super_admin", "admin", "warehouse_manager", "finance", "logistics"):
        return True
    if order.buyer_id == current.id:
        return True
    if current.has_any_role("vendor"):
        return any(i.vendor_id == current.id for i in order.items)
    return False