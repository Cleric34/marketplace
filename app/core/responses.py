"""Consistent JSON response envelopes."""

from typing import Any, Optional


def ok(data: Any = None, message: str = "success", meta: Optional[dict] = None) -> dict:
    body: dict[str, Any] = {"success": True, "message": message, "data": data}
    if meta is not None:
        body["meta"] = meta
    return body


def fail(message: str, errors: Any = None) -> dict:
    body: dict[str, Any] = {"success": False, "message": message, "data": None}
    if errors is not None:
        body["errors"] = errors
    return body


def paginate(items: list, total: int, page: int, page_size: int) -> dict:
    return ok(
        data=items,
        meta={
            "page": page,
            "page_size": page_size,
            "total": total,
            "pages": (total + page_size - 1) // page_size if page_size else 0,
        },
    )