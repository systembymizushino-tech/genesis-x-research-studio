"""Route groups for planned modules.

Each answers 501 ``module_not_implemented`` with the module's registry entry,
so clients can discover the namespace without mistaking it for a capability.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import requires
from genesis_x_core.errors import ModuleNotImplementedError
from modules.registry import load_catalog

IMPLEMENTED = {"datasets", "aging", "genomics", "causal", "quantum", "evidence", "knowledge-graph", "models", "workflows", "governance", "system", "experiments", "reports", "benchmarks", "lab", "manufacturing", "frontier"}


def build_planned_router() -> APIRouter:
    router = APIRouter(tags=["planned"])
    catalog = load_catalog()
    namespaces = {d.api_namespace: d for d in catalog.domains if d.api_namespace and d.api_namespace not in IMPLEMENTED}
    namespaces.setdefault("omics", next(d for d in catalog.domains if d.id == "A"))

    for namespace, domain in sorted(namespaces.items()):
        def handler(rest: str = "", _domain=domain, _ns=namespace) -> dict:
            raise ModuleNotImplementedError(
                f"/api/v1/{_ns} belongs to '{_domain.name}' (Domain {_domain.id}), which is {_domain.status.value}.",
                details={"domain": _domain.id, "status": _domain.status.value, "location": _domain.location, "additional_module": _domain.additional_module},
            )

        slug = namespace.replace("-", "_")
        for path, suffix in ((f"/{namespace}", "root"), (f"/{namespace}/{{rest:path}}", "any")):
            for method in ("GET", "POST"):
                router.add_api_route(path, handler, methods=[method], dependencies=[Depends(requires("module.read"))],
                                     operation_id=f"planned_{slug}_{suffix}_{method.lower()}", summary=f"{domain.name} (planned)",
                                     include_in_schema=suffix == "root" and method == "GET")
    return router
