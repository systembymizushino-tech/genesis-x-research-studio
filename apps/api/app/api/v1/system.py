"""/api/v1/system: health, readiness, capabilities and the module status registry."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text

from app import API_VERSION
from app.dependencies import UowDep, requires
from genesis_x_core.errors import NotFoundError
from genesis_x_workflows.definitions import list_workflows
from modules.registry import load_catalog

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health")
def health() -> dict:
    """Liveness only; unauthenticated so load balancers can probe it."""
    return {"status": "ok", "service": "genesis-x-api", "version": API_VERSION}


@router.get("/readiness", dependencies=[Depends(requires("system.read"))])
def readiness(request: Request, uow: UowDep) -> dict:
    checks = {}
    try:
        with uow() as session:
            session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001
        checks["database"] = "unavailable"
    try:
        import sklearn  # noqa: F401

        checks["science_extra"] = "installed"
    except ImportError:
        checks["science_extra"] = "missing"
    checks["workflows_registered"] = len(list_workflows())
    ready = checks["database"] == "ok"
    return {"ready": ready, "checks": checks, "environment": request.app.state.settings.environment}


@router.get("/capabilities", dependencies=[Depends(requires("system.read"))])
def capabilities() -> dict:
    catalog = load_catalog()
    return {
        "api_version": API_VERSION,
        "namespaces": [
            {"namespace": f"/api/v1/{d.api_namespace}", "domain": d.id, "name": d.name, "status": d.status.value}
            for d in catalog.domains if d.api_namespace
        ],
        "workflows": [w.id for w in list_workflows()],
    }


@router.get("/modules", dependencies=[Depends(requires("module.read"))])
def modules() -> dict:
    catalog = load_catalog()
    return {"updated": catalog.updated, "counts": catalog.counts(), **catalog.model_dump(mode="json", include={"services", "domains", "baseline"})}


@router.get("/modules/{module_id}", dependencies=[Depends(requires("module.read"))])
def module(module_id: str) -> dict:
    catalog = load_catalog()
    for entry in [*catalog.services, *catalog.domains, *catalog.baseline]:
        if entry.id == module_id:
            return entry.model_dump(mode="json")
    raise NotFoundError(f"Module '{module_id}' is not in the registry.")
