"""SupplyNexus API — enterprise multi-vendor marketplace backend."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware

from app import __version__
from app.api.v1 import admin, ai, auth, catalog, orders, shipments
from app.config import get_settings
from app.core.responses import fail
from app.database import init_db

settings = get_settings()
limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Cache-Control"] = "no-store"
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description=(
            "AI Multi-Vendor Marketplace & Logistics Management Platform. "
            "Enterprise workflow automation for buyers, vendors, warehouses, logistics, and finance."
        ),
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Access-Token"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content=fail("Validation failed", errors=exc.errors()),
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        # Never leak stack traces to clients
        return JSONResponse(status_code=500, content=fail("Internal server error"))

    @app.on_event("startup")
    def on_startup():
        init_db()

    @app.get("/health", tags=["System"])
    def health():
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": __version__,
            "time": datetime.now(timezone.utc).isoformat(),
            "database": "sqlite" if settings.database_url.startswith("sqlite") else "external",
        }

    @app.get("/", tags=["System"])
    def root():
        return {
            "name": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "health": "/health",
            "api": "/api/v1",
        }

    # Rate-limit login specifically
    auth.router.routes  # ensure loaded
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(catalog.router, prefix="/api/v1")
    app.include_router(orders.router, prefix="/api/v1")
    app.include_router(shipments.router, prefix="/api/v1")
    app.include_router(ai.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")

    # Attach limiter to login endpoint after include
    for route in app.routes:
        if getattr(route, "path", None) == "/api/v1/auth/login" and hasattr(route, "endpoint"):
            route.endpoint = limiter.limit(settings.rate_limit_login)(route.endpoint)

    return app


app = create_app()