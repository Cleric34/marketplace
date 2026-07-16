#!/usr/bin/env python3
"""Seed SupplyNexus with enterprise demo data."""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.config import get_settings
from app.core.audit import write_audit
from app.core.rbac import PERMISSIONS, ROLE_LEVELS, ROLE_PERMISSIONS
from app.core.security import hash_password, verify_password
from app.database import SessionLocal, init_db, reset_sqlite_database
from app.models import (
    Permission,
    Product,
    Role,
    RolePermission,
    User,
    UserRole,
    VendorRating,
    Warehouse,
    WarehouseInventory,
)

DEMO_PASSWORD = "Demo@12345"

USERS = [
    ("superadmin@supplynexus.com", "Asha SuperAdmin", "9000000001", "SupplyNexus HQ", ["super_admin"], None, {}),
    ("admin@supplynexus.com", "Ravi Admin", "9000000002", "SupplyNexus Ops", ["admin"], None, {}),
    ("buyer@acme.com", "Priya Buyer", "9000000003", "Acme Retail", ["buyer"], None, {}),
    ("buyer2@globex.com", "Arjun Procurement", "9000000004", "Globex Industries", ["buyer"], None, {}),
    (
        "vendor@northsteel.com",
        "Meera Vendor",
        "9000000005",
        "NorthSteel Components",
        ["vendor"],
        "VND-NORTH",
        {"on_time_rate": 96.0, "cancel_rate": 1.5, "avg_rating": 4.6},
    ),
    (
        "vendor@packlite.com",
        "Karthik Supplier",
        "9000000006",
        "PackLite Materials",
        ["vendor"],
        "VND-PACK",
        {"on_time_rate": 88.0, "cancel_rate": 4.0, "avg_rating": 4.1},
    ),
    (
        "vendor@agrochem.com",
        "Sana Agro",
        "9000000007",
        "AgroChem Inputs",
        ["vendor"],
        "VND-AGRO",
        {"on_time_rate": 72.0, "cancel_rate": 9.0, "avg_rating": 3.4},
    ),
    ("warehouse@supplynexus.com", "Deepak Warehouse", "9000000008", "WH Network", ["warehouse_manager"], None, {}),
    ("logistics@fastmove.com", "Imran Logistics", "9000000009", "FastMove Logistics", ["logistics"], None, {}),
    ("finance@supplynexus.com", "Nisha Finance", "9000000010", "SupplyNexus Finance", ["finance"], None, {}),
]

PRODUCTS = [
    ("STL-BOLT-M8", "Steel Bolt M8 Pack", "hardware", 120.0, "vendor@northsteel.com", 80, 4),
    ("STL-BRG-6205", "Ball Bearing 6205", "hardware", 340.0, "vendor@northsteel.com", 40, 5),
    ("PKG-BOX-L", "Corrugated Box L", "packaging", 45.0, "vendor@packlite.com", 200, 2),
    ("PKG-TAPE-48", "Packing Tape 48mm", "packaging", 28.0, "vendor@packlite.com", 150, 2),
    ("AGR-NPK-50", "NPK Fertilizer 50kg", "agri-inputs", 1450.0, "vendor@agrochem.com", 30, 6),
    ("AGR-SEED-RICE", "Hybrid Rice Seed 10kg", "agri-inputs", 890.0, "vendor@agrochem.com", 25, 7),
    ("STL-PIPE-1IN", "GI Pipe 1 inch", "hardware", 620.0, "vendor@northsteel.com", 50, 5),
    ("PKG-PALLET-STD", "Standard Wooden Pallet", "packaging", 780.0, "vendor@packlite.com", 20, 3),
]

WAREHOUSES = [
    ("WH-NORTH", "North Fulfillment Hub", "North", "Delhi", 200000),
    ("WH-WEST", "West Distribution Center", "West", "Mumbai", 180000),
    ("WH-SOUTH", "South Regional Warehouse", "South", "Chennai", 150000),
]


def _populate(db) -> None:
    perm_map: dict[str, Permission] = {}
    for code, desc in PERMISSIONS.items():
        p = Permission(code=code, description=desc)
        db.add(p)
        db.flush()
        perm_map[code] = p

    role_map: dict[str, Role] = {}
    for name, level in ROLE_LEVELS.items():
        r = Role(name=name, description=name.replace("_", " ").title(), level=level)
        db.add(r)
        db.flush()
        role_map[name] = r
        for code in ROLE_PERMISSIONS.get(name, []):
            db.add(RolePermission(role_id=r.id, permission_id=perm_map[code].id))

    user_map: dict[str, User] = {}
    for email, name, phone, company, roles, vendor_code, extra in USERS:
        u = User(
            email=email,
            password_hash=hash_password(DEMO_PASSWORD),
            full_name=name,
            phone=phone,
            company_name=company,
            vendor_code=vendor_code,
            on_time_rate=extra.get("on_time_rate", 100.0),
            cancel_rate=extra.get("cancel_rate", 0.0),
            avg_rating=extra.get("avg_rating", 0.0),
            vendor_tier="preferred" if extra.get("on_time_rate", 0) >= 90 else "standard",
        )
        db.add(u)
        db.flush()
        for role_name in roles:
            db.add(UserRole(user_id=u.id, role_id=role_map[role_name].id))
        user_map[email] = u

    wh_map = {}
    manager = user_map["warehouse@supplynexus.com"]
    for code, name, region, city, cap in WAREHOUSES:
        wh = Warehouse(
            code=code,
            name=name,
            region=region,
            city=city,
            capacity_units=cap,
            manager_id=manager.id,
        )
        db.add(wh)
        db.flush()
        wh_map[code] = wh

    stock_plan = {
        "STL-BOLT-M8": {"WH-NORTH": 500, "WH-WEST": 220, "WH-SOUTH": 80},
        "STL-BRG-6205": {"WH-NORTH": 180, "WH-WEST": 90, "WH-SOUTH": 40},
        "PKG-BOX-L": {"WH-NORTH": 800, "WH-WEST": 900, "WH-SOUTH": 300},
        "PKG-TAPE-48": {"WH-NORTH": 600, "WH-WEST": 450, "WH-SOUTH": 120},
        "AGR-NPK-50": {"WH-NORTH": 60, "WH-WEST": 25, "WH-SOUTH": 90},
        "AGR-SEED-RICE": {"WH-NORTH": 40, "WH-WEST": 15, "WH-SOUTH": 70},
        "STL-PIPE-1IN": {"WH-NORTH": 120, "WH-WEST": 200, "WH-SOUTH": 30},
        "PKG-PALLET-STD": {"WH-NORTH": 50, "WH-WEST": 80, "WH-SOUTH": 20},
    }

    for sku, name, category, price, vendor_email, reorder, lead in PRODUCTS:
        p = Product(
            sku=sku,
            name=name,
            category=category,
            description=f"{name} — enterprise catalog item",
            unit_price=price,
            unit="unit",
            vendor_id=user_map[vendor_email].id,
            reorder_point=reorder,
            lead_time_days=lead,
        )
        db.add(p)
        db.flush()
        for wh_code, qty in stock_plan.get(sku, {}).items():
            db.add(
                WarehouseInventory(
                    warehouse_id=wh_map[wh_code].id,
                    product_id=p.id,
                    quantity_on_hand=qty,
                    quantity_reserved=0,
                )
            )

    db.add(
        VendorRating(
            vendor_id=user_map["vendor@northsteel.com"].id,
            rater_id=user_map["buyer@acme.com"].id,
            score=5,
            comment="Excellent OTIF and packaging quality",
        )
    )
    db.add(
        VendorRating(
            vendor_id=user_map["vendor@agrochem.com"].id,
            rater_id=user_map["buyer2@globex.com"].id,
            score=3,
            comment="Delayed last two consignments",
        )
    )
    write_audit(
        db,
        actor_id=user_map["superadmin@supplynexus.com"].id,
        action="system.seed",
        resource_type="database",
        resource_id="initial",
        after={"users": len(USERS), "products": len(PRODUCTS), "warehouses": len(WAREHOUSES)},
    )


def seed(force: bool = False) -> None:
    settings = get_settings()
    print(f"Database URL: {settings.database_url}")

    if force:
        print("Force reseed: resetting database files...")
        reset_sqlite_database()

    init_db()
    db = SessionLocal()
    try:
        existing_users = db.query(User).count()
        if existing_users > 0 and not force:
            admin = db.query(User).filter(User.email == "admin@supplynexus.com").first()
            if admin and verify_password(DEMO_PASSWORD, admin.password_hash):
                print("Database already seeded and login hash is valid.")
                print(f"Users: {existing_users}")
                print(f"Try: admin@supplynexus.com / {DEMO_PASSWORD}")
                return
            print("Existing users found but demo password does not verify — reseeding...")
            db.close()
            seed(force=True)
            return

        if existing_users > 0 and force:
            # Should be empty after reset; if not, wipe via ORM
            from app.database import Base, engine

            Base.metadata.drop_all(bind=engine)
            init_db()

        _populate(db)
        db.commit()

        admin = db.query(User).filter(User.email == "admin@supplynexus.com").first()
        ok = bool(admin and verify_password(DEMO_PASSWORD, admin.password_hash))
        print("=" * 60)
        print("SupplyNexus seed complete")
        print("=" * 60)
        print(f"Database URL: {settings.database_url}")
        print(f"Password verify check: {'OK' if ok else 'FAILED'}")
        print(f"Password for all demo users: {DEMO_PASSWORD}")
        print("Accounts:")
        for email, name, *_ in USERS:
            print(f"  - {email:32} ({name})")
        print("=" * 60)
        if not ok:
            raise SystemExit("Seed finished but password verification failed")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Drop DB and reseed")
    args = parser.parse_args()
    seed(force=args.force)
