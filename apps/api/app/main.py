"""FastAPI application factory."""
from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import API_VERSION
from app.api.v1 import aging, causal, datasets, evidence, experiments, frontier, genomics, governance, knowledge, lab, manufacturing, models, quantum, reports, system, workflows
from app.api.v1.planned import build_planned_router
from app.core.config import Settings
from app.core.errors import install_error_handlers
from genesis_x_monitoring.logging import configure_logging
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.db import create_all, make_engine, make_session_factory, session_scope
from modules.registry import sync_to_db
from workflows import load_all

log = logging.getLogger("genesis_x.api")


def _migrate(database_url: str) -> None:
    from app.cli import alembic_upgrade

    alembic_upgrade(database_url)


def create_app(settings: Settings | None = None, *, create_schema: bool = False) -> FastAPI:
    """Build the API. ``create_schema`` is for tests and throwaway databases only."""
    settings = settings or Settings.from_env()
    configure_logging()
    load_all()
    engine = make_engine(settings.database_url)
    if create_schema:
        create_all(engine)
    elif settings.auto_migrate:
        _migrate(settings.database_url)
    factory = make_session_factory(engine)
    with session_scope(factory) as session:
        sync_to_db(session)

    app = FastAPI(
        title="GENESIS-X Research API",
        version=API_VERSION,
        description=(
            "Evidence-first research platform API (AGE-X, OMNI-GENOME-X and connected modules). "
            "Long-running analyses return a workflow run id. Predictions carry model version, validation status, provenance and limitations."
        ),
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = factory

    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["Authorization", "X-API-Key", "Content-Type", "Idempotency-Key"])

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = request.headers.get("x-request-id") or new_id("request")
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        log.info("request", extra={"request_id": request.state.request_id, "path": request.url.path, "status": response.status_code,
                                   "duration_ms": round((time.perf_counter() - started) * 1000, 1), "principal": getattr(request.state, "principal", None)})
        return response

    install_error_handlers(app)
    for router in (system.router, datasets.router, models.router, evidence.router, evidence.graph, workflows.router, governance.router,
                   aging.router, genomics.router, causal.router, knowledge.router, quantum.router, experiments.router, reports.router, reports.benchmarks, lab.router, manufacturing.router, frontier.router):
        app.include_router(router, prefix="/api/v1")
    app.include_router(build_planned_router(), prefix="/api/v1")

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {"service": "GENESIS-X Research API", "version": API_VERSION, "docs": "/docs", "health": "/api/v1/system/health"}

    return app


def get_app() -> FastAPI:
    """Uvicorn factory entry point: ``uvicorn app.main:get_app --factory``."""
    return create_app()
