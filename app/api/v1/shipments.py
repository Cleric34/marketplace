"""Shipments API."""

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session, joinedload

from app.core.deps import CurrentUser, require_permissions
from app.core.responses import ok, paginate
from app.database import get_db
from app.models import Shipment
from app.schemas.marketplace import ShipmentCreate, ShipmentOut, ShipmentStatusIn
from app.services.shipments import create_shipment, update_shipment_status

router = APIRouter(prefix="/shipments", tags=["Shipments"])


def _ser(s: Shipment) -> dict:
    return ShipmentOut.model_validate(s).model_dump()


@router.post("")
def create(
    payload: ShipmentCreate,
    request: Request,
    current: Annotated[CurrentUser, Depends(require_permissions("shipment:write"))],
    db: Session = Depends(get_db),
):
    logistics_id = payload.logistics_user_id
    if current.has_any_role("logistics") and not logistics_id:
        logistics_id = current.id
    shipment = create_shipment(
        db,
        order_id=payload.order_id,
        logistics_user_id=logistics_id,
        vehicle_name=payload.vehicle_name,
        vehicle_no=payload.vehicle_no,
        capacity_kg=payload.capacity_kg,
        actor_id=current.id,
        ip=request.client.host if request.client else "",
    )
    return ok(_ser(shipment), message="shipment created")


@router.get("")
def list_shipments(
    current: Annotated[CurrentUser, Depends(require_permissions("shipment:read"))],
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
):
    query = db.query(Shipment).options(joinedload(Shipment.events))
    if current.has_any_role("logistics") and not current.has_any_role("admin", "super_admin"):
        query = query.filter(Shipment.logistics_user_id == current.id)
    if status_filter:
        query = query.filter(Shipment.status == status_filter)
    total = query.count()
    rows = query.order_by(Shipment.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginate([_ser(r) for r in rows], total, page, page_size)


@router.get("/{shipment_id}")
def get_shipment(
    shipment_id: int,
    current: Annotated[CurrentUser, Depends(require_permissions("shipment:read"))],
    db: Session = Depends(get_db),
):
    s = db.query(Shipment).options(joinedload(Shipment.events)).filter(Shipment.id == shipment_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if (
        current.has_any_role("logistics")
        and not current.has_any_role("admin", "super_admin")
        and s.logistics_user_id != current.id
    ):
        raise HTTPException(status_code=403, detail="Forbidden")
    return ok(_ser(s))


@router.post("/{shipment_id}/status")
def set_status(
    shipment_id: int,
    payload: ShipmentStatusIn,
    request: Request,
    current: Annotated[CurrentUser, Depends(require_permissions("shipment:write"))],
    db: Session = Depends(get_db),
):
    s = update_shipment_status(
        db,
        shipment_id,
        payload.status,
        payload.note,
        payload.location,
        actor_id=current.id,
        ip=request.client.host if request.client else "",
    )
    return ok(_ser(s), message="shipment updated")