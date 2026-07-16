"""Immutable hash-chained audit logging."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import AuditLog


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_last_hash(db: Session) -> str:
    last = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    return last.entry_hash if last else "GENESIS"


def write_audit(
    db: Session,
    *,
    actor_id: Optional[int],
    action: str,
    resource_type: str = "",
    resource_id: str = "",
    before: Any = None,
    after: Any = None,
    ip_address: str = "",
    user_agent: str = "",
    commit: bool = False,
) -> AuditLog:
    prev_hash = get_last_hash(db)
    before_json = _canonical(before) if before is not None else ""
    after_json = _canonical(after) if after is not None else ""
    material = {
        "prev_hash": prev_hash,
        "actor_id": actor_id,
        "action": action,
        "resource_type": resource_type,
        "resource_id": str(resource_id),
        "before": before_json,
        "after": after_json,
    }
    entry_hash = _hash(_canonical(material))

    row = AuditLog(
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        before_json=before_json,
        after_json=after_json,
        ip_address=ip_address or "",
        user_agent=(user_agent or "")[:255],
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(row)
    if commit:
        db.commit()
        db.refresh(row)
    else:
        db.flush()
    return row


def verify_audit_chain(db: Session) -> dict[str, Any]:
    rows = db.query(AuditLog).order_by(AuditLog.id.asc()).all()
    if not rows:
        return {"valid": True, "count": 0, "broken_at": None}

    expected_prev = "GENESIS"
    for row in rows:
        if row.prev_hash != expected_prev:
            return {"valid": False, "count": len(rows), "broken_at": row.id, "reason": "prev_hash mismatch"}
        material = {
            "prev_hash": row.prev_hash,
            "actor_id": row.actor_id,
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "before": row.before_json,
            "after": row.after_json,
        }
        if _hash(_canonical(material)) != row.entry_hash:
            return {"valid": False, "count": len(rows), "broken_at": row.id, "reason": "entry_hash mismatch"}
        expected_prev = row.entry_hash
    return {"valid": True, "count": len(rows), "broken_at": None}