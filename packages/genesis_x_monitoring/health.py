"""Readiness checks: is the database reachable, are the optional extras installed, how many workflows are registered."""
from __future__ import annotations

import importlib.util
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from sqlalchemy import text

# Optional extras and the import that proves each is installed.
EXTRAS = {"science_extra": "sklearn", "quantum_extra": "pyscf", "data_extra": "cellxgene_census"}


def extras() -> dict[str, str]:
    return {name: "installed" if importlib.util.find_spec(module) else "missing" for name, module in EXTRAS.items()}


def readiness(session_scope: Callable[[], AbstractContextManager[Any]], workflows_registered: int) -> dict[str, Any]:
    """Ready means the database answers; missing extras only limit what can run and are reported, not fatal."""
    checks: dict[str, Any] = {}
    try:
        with session_scope() as session:
            session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001 - any failure means not ready; the reason is in the server log
        checks["database"] = "unavailable"
    checks |= extras()
    checks["workflows_registered"] = workflows_registered
    return {"ready": checks["database"] == "ok", "checks": checks}
