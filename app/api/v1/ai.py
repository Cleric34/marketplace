"""AI recommendation endpoints — real LLM only (BYOK)."""

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.deps import CurrentUser, require_permissions
from app.core.responses import ok
from app.database import get_db
from app.schemas.ai_settings import AIQueryIn, AISettingsUpdate
from app.services import ai_engine, ai_settings_store
from app.services.llm_client import LLMError, test_connection

router = APIRouter(prefix="/ai", tags=["AI"])


@router.get("/settings")
def get_ai_settings(
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
):
    """Public AI settings (API key masked). Any AI user can view status."""
    return ok(ai_settings_store.get_public_settings())


@router.put("/settings")
def update_ai_settings(
    payload: AISettingsUpdate,
    request: Request,
    current: Annotated[CurrentUser, Depends(require_permissions("ai:configure"))],
    db: Session = Depends(get_db),
):
    """Configure provider/model/API key from UI (no code/.env edits needed)."""
    try:
        ai_settings_store.update_settings(
            provider=payload.provider,
            model=payload.model,
            api_key=payload.api_key,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
            enabled=payload.enabled,
            clear_api_key=payload.clear_api_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    write_audit(
        db,
        actor_id=current.id,
        action="ai.settings.update",
        resource_type="ai_settings",
        resource_id="runtime",
        after={
            "provider": payload.provider,
            "model": payload.model,
            "enabled": payload.enabled,
            "api_key_updated": bool(payload.api_key) or payload.clear_api_key,
        },
        ip_address=request.client.host if request.client else "",
        commit=True,
    )
    return ok(ai_settings_store.get_public_settings(), message="AI settings updated")


@router.post("/settings/test")
def test_ai_settings(
    current: Annotated[CurrentUser, Depends(require_permissions("ai:configure"))],
):
    """Live provider call to verify BYOK key + model."""
    try:
        result = test_connection()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return ok(result, message="AI connection successful")


@router.get("/demand-forecast")
def demand_forecast(
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
    product_id: Optional[int] = None,
    horizon_days: int = Query(7, ge=1, le=90),
):
    return ok(ai_engine.demand_forecast(db, product_id=product_id, horizon_days=horizon_days))


@router.get("/low-stock")
def low_stock(
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
):
    return ok(ai_engine.low_stock_prediction(db))


@router.get("/vendor-scores")
def vendor_scores(
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
):
    return ok(ai_engine.vendor_scoring(db))


@router.get("/warehouse-recommend/{order_id}")
def warehouse_recommend(
    order_id: int,
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
):
    return ok(ai_engine.warehouse_recommendation(db, order_id))


@router.get("/shipment-optimize/{order_id}")
def shipment_optimize(
    order_id: int,
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
):
    return ok(ai_engine.shipment_optimization(db, order_id))


@router.get("/fraud-signals")
def fraud(
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
    order_id: Optional[int] = None,
):
    return ok(ai_engine.fraud_signals(db, order_id=order_id))


@router.get("/rebalance")
def rebalance(
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
):
    return ok(ai_engine.inventory_rebalance(db))


@router.get("/insights")
def insights(
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
):
    return ok(ai_engine.business_insights(db))


@router.post("/copilot")
def copilot(
    payload: AIQueryIn,
    current: Annotated[CurrentUser, Depends(require_permissions("ai:query"))],
    db: Session = Depends(get_db),
):
    return ok(ai_engine.nl_analytics(db, payload.question))
