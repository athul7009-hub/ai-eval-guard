from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.metrics import metrics
from app.routers import apps, auth, datasets, evaluations, health, mcp, reports, security, workflows
from app.seed import seed_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    init_db()
    if settings.allow_dev_seed:
        db = SessionLocal()
        try:
            seed_database(db, run_initial_evals=True)
        finally:
            db.close()
    if settings.app_env.lower() == "production":
        if settings.allow_dev_seed:
            logger.warning("SECURITY WARNING: ALLOW_DEV_SEED=true in production. Disable and revoke demo keys.")
        if settings.jwt_secret in ("dev-only-secret-change-in-production", "change-me-in-production-32-chars-min"):
            logger.warning("SECURITY WARNING: Using default JWT_SECRET in production. Set a strong random secret.")
        if settings.allow_private_endpoints:
            logger.warning("SECURITY WARNING: ALLOW_PRIVATE_ENDPOINTS=true in production exposes SSRF risk.")
        if not settings.redact_pii_on_store:
            logger.warning("SECURITY WARNING: REDACT_PII_ON_STORE=false — raw PII/secrets may be persisted in DB.")
    logger.info("%s v%s started (%s)", settings.app_name, settings.app_version, settings.app_env)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Production-ready AI Application Evaluation, Groundedness, Security Red-Teaming, "
            "LangGraph Orchestration, and MCP Integration Platform."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def observability_and_security_headers(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start
        metrics.inc_request(request.method, request.url.path, response.status_code, duration)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(apps.router)
    app.include_router(datasets.router)
    app.include_router(evaluations.router)
    app.include_router(security.router)
    app.include_router(workflows.router)
    app.include_router(mcp.router)
    app.include_router(reports.router)

    return app


app = create_app()
