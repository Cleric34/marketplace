"""AI recommendation engine powered by real LLMs (BYOK).

All AI endpoints call OpenAI or Gemini with the key configured in AI Settings.
No rule-based fake AI responses are returned as model output.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Forecast
from app.services import ai_context, ai_settings_store
from app.services.llm_client import LLMError, generate_structured_insight


def _run(
    db: Session,
    task: str,
    *,
    product_id: Optional[int] = None,
    order_id: Optional[int] = None,
    horizon_days: int = 7,
    question: Optional[str] = None,
) -> dict[str, Any]:
    try:
        settings = ai_settings_store.require_configured()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    context = ai_context.build_context_for_task(
        db,
        task,
        product_id=product_id,
        order_id=order_id,
        horizon_days=horizon_days,
    )

    try:
        result = generate_structured_insight(
            task=task,
            context=context,
            question=question,
            settings=settings,
        )
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=f"LLM provider error: {exc}") from exc
    except Exception as exc:  # network/parsing edge cases
        raise HTTPException(status_code=502, detail=f"AI request failed: {exc}") from exc

    # Persist forecast snapshots when relevant
    if task == "demand_forecast":
        series = (result.get("metrics") or {}).get("series") or context.get("products_demand") or []
        if isinstance(series, list):
            for row in series[:20]:
                if not isinstance(row, dict):
                    continue
                pid = row.get("product_id")
                if not pid:
                    continue
                db.add(
                    Forecast(
                        entity_type="product",
                        entity_id=int(pid),
                        horizon_days=horizon_days,
                        payload_json=json.dumps(row, default=str),
                        confidence=float(result.get("confidence") or 0.7),
                    )
                )
            db.commit()

    # Always include factual context excerpt for auditability
    result.setdefault("metrics", {})
    if "source_overview" not in result["metrics"]:
        result["metrics"]["source_overview"] = context.get("overview", {})
    result["llm"] = True
    return result


def demand_forecast(
    db: Session, product_id: int | None = None, horizon_days: int = 7
) -> dict[str, Any]:
    return _run(
        db,
        "demand_forecast",
        product_id=product_id,
        horizon_days=horizon_days,
        question=(
            f"Forecast demand for the next {horizon_days} days. "
            "Identify SKUs to restock and quantify gaps using historical_qty, on_hand, reorder_point, lead_time_days."
        ),
    )


def low_stock_prediction(db: Session) -> dict[str, Any]:
    return _run(
        db,
        "low_stock",
        question=(
            "Identify SKUs at stockout risk using available stock, reorder points, lead times, and demand velocity. "
            "Return urgent reorder actions."
        ),
    )


def vendor_scoring(db: Session) -> dict[str, Any]:
    return _run(
        db,
        "vendor_scoring",
        question=(
            "Score each vendor (A-F) using on_time_rate, cancel_rate, avg_rating, and order_lines. "
            "Recommend which vendors to prefer or review."
        ),
    )


def warehouse_recommendation(db: Session, order_id: int) -> dict[str, Any]:
    return _run(
        db,
        "warehouse_recommendation",
        order_id=order_id,
        question=(
            f"Recommend the best warehouse allocation for order_id={order_id} using coverage and region fit. "
            "Name the warehouse code and explain why."
        ),
    )


def shipment_optimization(db: Session, order_id: int) -> dict[str, Any]:
    return _run(
        db,
        "shipment_optimization",
        order_id=order_id,
        question=(
            f"Propose shipment optimization for order_id={order_id}: cost/ETA considerations, priority handling, "
            "and operational next steps for logistics."
        ),
    )


def fraud_signals(db: Session, order_id: int | None = None) -> dict[str, Any]:
    q = "Detect anomalous or high-risk orders using amount, priority, and buyer patterns."
    if order_id:
        q += f" Focus on order_id={order_id}."
    return _run(db, "fraud_signals", order_id=order_id, question=q)


def inventory_rebalance(db: Session) -> dict[str, Any]:
    return _run(
        db,
        "inventory_rebalance",
        question=(
            "Propose inventory rebalancing moves across warehouses for SKUs that are imbalanced "
            "relative to reorder points and regional stock."
        ),
    )


def business_insights(db: Session) -> dict[str, Any]:
    return _run(
        db,
        "business_insights",
        question=(
            "Produce an executive operations brief: pipeline health, GMV, risks, and top recommended actions."
        ),
    )


def nl_analytics(db: Session, question: str) -> dict[str, Any]:
    return _run(
        db,
        "nl_copilot",
        question=question,
    )
