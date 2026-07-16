"""Marketplace domain schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class ProductCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=200)
    category: str = Field(default="general", max_length=100)
    description: str = Field(default="", max_length=2000)
    unit_price: float = Field(gt=0, le=10_000_000)
    unit: str = Field(default="unit", max_length=30)
    lead_time_days: int = Field(default=3, ge=0, le=365)
    reorder_point: int = Field(default=50, ge=0, le=1_000_000)


class ProductOut(BaseModel):
    id: int
    sku: str
    name: str
    category: str
    description: str
    unit_price: float
    unit: str
    vendor_id: int
    is_active: bool
    lead_time_days: int
    reorder_point: int

    model_config = {"from_attributes": True}


class InventoryAdjust(BaseModel):
    warehouse_id: int
    product_id: int
    quantity_delta: int = Field(..., ge=-1_000_000, le=1_000_000)
    reason: str = Field(default="adjustment", max_length=200)


class InventoryOut(BaseModel):
    id: int
    warehouse_id: int
    product_id: int
    quantity_on_hand: int
    quantity_reserved: int
    available: int

    model_config = {"from_attributes": True}


class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=100_000)


class OrderCreate(BaseModel):
    items: List[OrderItemIn] = Field(min_length=1, max_length=100)
    shipping_city: str = Field(default="", max_length=100)
    shipping_region: str = Field(default="", max_length=100)
    notes: str = Field(default="", max_length=2000)
    priority: str = Field(default="normal")

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        v = v.lower().strip()
        if v not in {"normal", "rush", "critical"}:
            raise ValueError("priority must be normal|rush|critical")
        return v


class OrderItemOut(BaseModel):
    id: int
    product_id: int
    vendor_id: int
    quantity: int
    unit_price: float
    line_total: float

    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: int
    order_number: str
    buyer_id: int
    status: str
    warehouse_id: Optional[int]
    total_amount: float
    currency: str
    notes: str
    shipping_city: str
    shipping_region: str
    priority: str
    created_at: datetime
    items: List[OrderItemOut] = []

    model_config = {"from_attributes": True}


class AllocateOrderIn(BaseModel):
    warehouse_id: Optional[int] = None  # None = AI recommend


class ShipmentCreate(BaseModel):
    order_id: int
    logistics_user_id: Optional[int] = None
    vehicle_name: str = Field(default="", max_length=120)
    vehicle_no: str = Field(default="", max_length=40)
    capacity_kg: float = Field(default=1000, ge=0)


class ShipmentStatusIn(BaseModel):
    status: str
    note: str = Field(default="", max_length=500)
    location: str = Field(default="", max_length=200)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = {"pending", "assigned", "in_transit", "delivered", "delayed", "cancelled"}
        v = v.lower().strip()
        if v not in allowed:
            raise ValueError(f"status must be one of {sorted(allowed)}")
        return v


class ShipmentEventOut(BaseModel):
    id: int
    status: str
    note: str
    location: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ShipmentOut(BaseModel):
    id: int
    shipment_number: str
    order_id: int
    logistics_user_id: Optional[int]
    status: str
    vehicle_name: str
    vehicle_no: str
    estimated_cost: float
    eta_hours: float
    events: List[ShipmentEventOut] = []

    model_config = {"from_attributes": True}


class VendorRatingIn(BaseModel):
    vendor_id: int
    order_id: Optional[int] = None
    score: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


class WarehouseOut(BaseModel):
    id: int
    code: str
    name: str
    region: str
    city: str
    capacity_units: int
    is_active: bool

    model_config = {"from_attributes": True}


class TransactionOut(BaseModel):
    id: int
    order_id: Optional[int]
    txn_type: str
    amount: float
    status: str
    reference: str
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationOut(BaseModel):
    id: int
    title: str
    body: str
    category: str
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditOut(BaseModel):
    id: int
    actor_id: Optional[int]
    action: str
    resource_type: str
    resource_id: str
    prev_hash: str
    entry_hash: str
    created_at: datetime
    ip_address: str

    model_config = {"from_attributes": True}


# AI schemas live in app/schemas/ai_settings.py (BYOK LLM)