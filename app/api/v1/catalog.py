"""Product catalog, warehouses, inventory."""

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.deps import CurrentUser, require_permissions
from app.core.responses import ok, paginate
from app.database import get_db
from app.models import Product, Warehouse, WarehouseInventory
from app.schemas.marketplace import (
    InventoryAdjust,
    InventoryOut,
    ProductCreate,
    ProductOut,
    WarehouseOut,
)

router = APIRouter(tags=["Catalog & Inventory"])


@router.get("/products")
def list_products(
    current: Annotated[CurrentUser, Depends(require_permissions("product:read"))],
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: Optional[str] = None,
    category: Optional[str] = None,
    vendor_id: Optional[int] = None,
):
    query = db.query(Product).filter(Product.is_active.is_(True))
    if q:
        like = f"%{q.strip()}%"
        query = query.filter((Product.name.ilike(like)) | (Product.sku.ilike(like)))
    if category:
        query = query.filter(Product.category == category)
    if vendor_id:
        query = query.filter(Product.vendor_id == vendor_id)
    # Vendors only see own products unless admin
    if current.has_any_role("vendor") and not current.has_any_role("admin", "super_admin", "buyer", "warehouse_manager"):
        query = query.filter(Product.vendor_id == current.id)

    total = query.count()
    rows = query.order_by(Product.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    data = [ProductOut.model_validate(r).model_dump() for r in rows]
    return paginate(data, total, page, page_size)


@router.post("/products")
def create_product(
    payload: ProductCreate,
    request: Request,
    current: Annotated[CurrentUser, Depends(require_permissions("product:write"))],
    db: Session = Depends(get_db),
):
    if db.query(Product).filter(Product.sku == payload.sku.upper()).first():
        raise HTTPException(status_code=400, detail="SKU already exists")
    vendor_id = current.id
    if not current.has_any_role("vendor", "admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Only vendors/admins can create products")
    if current.has_any_role("admin", "super_admin") and not current.has_any_role("vendor"):
        # admin creating on behalf needs vendor_id — default to self for demo
        vendor_id = current.id

    product = Product(
        sku=payload.sku.upper().strip(),
        name=payload.name.strip(),
        category=payload.category.strip(),
        description=payload.description.strip(),
        unit_price=payload.unit_price,
        unit=payload.unit,
        vendor_id=vendor_id,
        lead_time_days=payload.lead_time_days,
        reorder_point=payload.reorder_point,
    )
    db.add(product)
    db.flush()
    write_audit(
        db,
        actor_id=current.id,
        action="product.create",
        resource_type="product",
        resource_id=str(product.id),
        after=ProductOut.model_validate(product).model_dump(),
        ip_address=request.client.host if request.client else "",
    )
    db.commit()
    db.refresh(product)
    return ok(ProductOut.model_validate(product).model_dump(), message="product created")


@router.get("/warehouses")
def list_warehouses(
    current: Annotated[CurrentUser, Depends(require_permissions("inventory:read"))],
    db: Session = Depends(get_db),
):
    rows = db.query(Warehouse).filter(Warehouse.is_active.is_(True)).all()
    return ok([WarehouseOut.model_validate(r).model_dump() for r in rows])


@router.get("/inventory")
def list_inventory(
    current: Annotated[CurrentUser, Depends(require_permissions("inventory:read"))],
    db: Session = Depends(get_db),
    warehouse_id: Optional[int] = None,
    product_id: Optional[int] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    query = db.query(WarehouseInventory)
    if warehouse_id:
        query = query.filter(WarehouseInventory.warehouse_id == warehouse_id)
    if product_id:
        query = query.filter(WarehouseInventory.product_id == product_id)
    total = query.count()
    rows = query.order_by(WarehouseInventory.id.asc()).offset((page - 1) * page_size).limit(page_size).all()
    data = []
    for r in rows:
        data.append(
            {
                "id": r.id,
                "warehouse_id": r.warehouse_id,
                "product_id": r.product_id,
                "quantity_on_hand": r.quantity_on_hand,
                "quantity_reserved": r.quantity_reserved,
                "available": r.available,
            }
        )
    return paginate(data, total, page, page_size)


@router.post("/inventory/adjust")
def adjust_inventory(
    payload: InventoryAdjust,
    request: Request,
    current: Annotated[CurrentUser, Depends(require_permissions("inventory:write"))],
    db: Session = Depends(get_db),
):
    inv = (
        db.query(WarehouseInventory)
        .filter(
            WarehouseInventory.warehouse_id == payload.warehouse_id,
            WarehouseInventory.product_id == payload.product_id,
        )
        .with_for_update()
        .first()
    )
    if not inv:
        inv = WarehouseInventory(
            warehouse_id=payload.warehouse_id,
            product_id=payload.product_id,
            quantity_on_hand=0,
            quantity_reserved=0,
        )
        db.add(inv)
        db.flush()

    before = {"on_hand": inv.quantity_on_hand, "reserved": inv.quantity_reserved}
    new_qty = inv.quantity_on_hand + payload.quantity_delta
    if new_qty < 0:
        raise HTTPException(status_code=400, detail="Resulting on-hand quantity cannot be negative")
    if new_qty < inv.quantity_reserved:
        raise HTTPException(status_code=400, detail="On-hand cannot fall below reserved quantity")
    inv.quantity_on_hand = new_qty
    write_audit(
        db,
        actor_id=current.id,
        action="inventory.adjust",
        resource_type="warehouse_inventory",
        resource_id=str(inv.id),
        before=before,
        after={"on_hand": inv.quantity_on_hand, "delta": payload.quantity_delta, "reason": payload.reason},
        ip_address=request.client.host if request.client else "",
    )
    db.commit()
    db.refresh(inv)
    return ok(
        {
            "id": inv.id,
            "warehouse_id": inv.warehouse_id,
            "product_id": inv.product_id,
            "quantity_on_hand": inv.quantity_on_hand,
            "quantity_reserved": inv.quantity_reserved,
            "available": inv.available,
        },
        message="inventory adjusted",
    )