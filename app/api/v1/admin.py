"""Finance, audit, notifications, analytics."""

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.audit import verify_audit_chain
from app.core.deps import CurrentUser, require_permissions
from app.core.responses import ok, paginate
from app.database import get_db
from app.models import AuditLog, Notification, Order, Product, Shipment, Transaction, User, Warehouse
from app.schemas.marketplace import AuditOut, NotificationOut, TransactionOut

router = APIRouter(tags=["Admin Finance Audit"])


@router.get("/finance/transactions")
def transactions(
    current: Annotated[CurrentUser, Depends(require_permissions("finance:read"))],
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    query = db.query(Transaction)
    total = query.count()
    rows = query.order_by(Transaction.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginate([TransactionOut.model_validate(r).model_dump() for r in rows], total, page, page_size)


@router.get("/finance/summary")
def finance_summary(
    current: Annotated[CurrentUser, Depends(require_permissions("finance:read"))],
    db: Session = Depends(get_db),
):
    gmv = db.query(func.coalesce(func.sum(Order.total_amount), 0)).filter(
        Order.status.notin_(["cancelled", "draft"])
    ).scalar()
    completed = db.query(func.coalesce(func.sum(Transaction.amount), 0)).filter(
        Transaction.status == "completed"
    ).scalar()
    pending = db.query(func.coalesce(func.sum(Transaction.amount), 0)).filter(
        Transaction.status == "pending"
    ).scalar()
    return ok(
        {
            "gmv": float(gmv or 0),
            "completed_volume": float(completed or 0),
            "pending_volume": float(pending or 0),
            "currency": "INR",
        }
    )


@router.get("/audit/logs")
def audit_logs(
    current: Annotated[CurrentUser, Depends(require_permissions("audit:read"))],
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    action: Optional[str] = None,
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    total = query.count()
    rows = query.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginate([AuditOut.model_validate(r).model_dump() for r in rows], total, page, page_size)


@router.get("/audit/verify")
def audit_verify(
    current: Annotated[CurrentUser, Depends(require_permissions("audit:read"))],
    db: Session = Depends(get_db),
):
    return ok(verify_audit_chain(db), message="audit chain verification")


@router.get("/notifications")
def notifications(
    current: Annotated[CurrentUser, Depends(require_permissions("notification:read"))],
    db: Session = Depends(get_db),
    unread_only: bool = False,
):
    query = db.query(Notification).filter(Notification.user_id == current.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    rows = query.order_by(Notification.id.desc()).limit(50).all()
    return ok([NotificationOut.model_validate(r).model_dump() for r in rows])


@router.post("/notifications/{notification_id}/read")
def mark_read(
    notification_id: int,
    current: Annotated[CurrentUser, Depends(require_permissions("notification:read"))],
    db: Session = Depends(get_db),
):
    row = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current.id)
        .first()
    )
    if row:
        row.is_read = True
        db.commit()
    return ok({"id": notification_id, "is_read": True})


@router.get("/analytics/overview")
def analytics_overview(
    current: Annotated[CurrentUser, Depends(require_permissions("analytics:read"))],
    db: Session = Depends(get_db),
):
    by_status = dict(
        db.query(Order.status, func.count(Order.id)).group_by(Order.status).all()
    )
    return ok(
        {
            "users": db.query(func.count(User.id)).scalar() or 0,
            "products": db.query(func.count(Product.id)).scalar() or 0,
            "warehouses": db.query(func.count(Warehouse.id)).scalar() or 0,
            "orders": db.query(func.count(Order.id)).scalar() or 0,
            "shipments": db.query(func.count(Shipment.id)).scalar() or 0,
            "orders_by_status": by_status,
            "gmv": float(
                db.query(func.coalesce(func.sum(Order.total_amount), 0))
                .filter(Order.status.notin_(["cancelled", "draft"]))
                .scalar()
                or 0
            ),
        }
    )