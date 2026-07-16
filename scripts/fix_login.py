#!/usr/bin/env python3
"""Quick local diagnosis for login problems."""

from __future__ import annotations

import os
import sys

import requests

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from app.config import get_settings
from app.core.security import verify_password
from app.database import SessionLocal, init_db
from app.models import User

EMAIL = "admin@supplynexus.com"
PASSWORD = "Demo@12345"
API = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def main() -> None:
    settings = get_settings()
    print("=== SupplyNexus login diagnosis ===")
    print(f"DB URL: {settings.database_url}")
    print(f"API URL: {API}")

    init_db()
    db = SessionLocal()
    try:
        users = db.query(User).count()
        print(f"Users in DB: {users}")
        admin = db.query(User).filter(User.email == EMAIL).first()
        if not admin:
            print("FAIL: admin user missing. Run: python scripts/seed.py --force")
            return
        ok = verify_password(PASSWORD, admin.password_hash)
        print(f"Password hash verify for {EMAIL}: {'OK' if ok else 'FAIL'}")
        if not ok:
            print("Run: python scripts/seed.py --force")
            return
    finally:
        db.close()

    try:
        h = requests.get(f"{API}/health", timeout=5)
        print(f"API health: {h.status_code} {h.text[:120]}")
    except Exception as exc:
        print(f"FAIL: API not reachable at {API}: {exc}")
        print("Start API: uvicorn app.main:app --reload --port 8000")
        return

    r = requests.post(
        f"{API}/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
        timeout=10,
    )
    print(f"Login HTTP {r.status_code}: {r.text[:200]}")
    if r.status_code == 200:
        print("SUCCESS — use admin@supplynexus.com / Demo@12345 in the UI")
    else:
        print("FAIL — API is using a different DB than seed. Restart API after reseed.")


if __name__ == "__main__":
    main()
