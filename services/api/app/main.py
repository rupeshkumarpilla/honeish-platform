"""HONEISH API application factory.  Run: uv run uvicorn app.main:app --port 8000 --no-proxy-headers"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.middleware import ApiGuardMiddleware
from app.db.session import get_engine
from app.routers import (
    admin_analytics,
    admin_auth,
    admin_commerce,
    admin_ops,
    admin_resources,
    connector,
    public,
    shop,
)

API_VERSION = "2.0.0"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.validate_for_runtime()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    prod = settings.is_production_like
    app = FastAPI(
        title="HONEISH API",
        version=API_VERSION,
        docs_url=None if prod else "/docs",
        redoc_url=None,
        openapi_url=None if prod else "/openapi.json",
    )
    # The website calls the API same-origin through its proxy; CORS is only for other approved origins (reads).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Idempotency-Key"],
        max_age=600,
    )
    app.add_middleware(
        ApiGuardMiddleware,
        max_body_bytes=settings.max_body_bytes,
        max_upload_bytes=settings.max_upload_bytes,
        hsts=prod,
    )
    register_error_handlers(app)
    for r in (
        public.router,
        public.media,
        admin_auth.router,
        admin_ops.router,
        admin_commerce.router,
        admin_analytics.router,
        admin_resources.router,
        connector.router,
        shop.router,
        shop.webhooks,
    ):
        app.include_router(r)

    @app.get("/v1/health/live", tags=["health"])
    def live() -> dict:
        return {"status": "ok", "version": API_VERSION}

    @app.get("/v1/health/ready", tags=["health"])
    def ready() -> dict:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ready"}

    return app


app = create_app()
