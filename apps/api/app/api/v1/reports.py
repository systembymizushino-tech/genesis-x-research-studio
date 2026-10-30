"""/api/v1/reports and /api/v1/benchmarks: reproducibility records and benchmark definitions."""
from __future__ import annotations

import json
from pathlib import Path

import yaml
from fastapi import APIRouter
from sqlalchemy import select

from app.dependencies import PrincipalDep, UowDep
from app.schemas import serializers as S
from genesis_x_core.storage.orm import Result
from genesis_x_governance.permissions import require
from genesis_x_validation.reproducibility import ReproducibilityPassport, verify_outputs
from genesis_x_workflows import engine
from genesis_x_workflows.definitions import results_root

router = APIRouter(prefix="/reports", tags=["reports"])
benchmarks = APIRouter(prefix="/benchmarks", tags=["benchmarks"])
BENCHMARK_DIR = Path(__file__).resolve().parents[5] / "benchmarks"


@router.get("/runs/{run_id}")
def run_report(run_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    """Run, results, and its reproducibility passport with output re-verification."""
    require(principal, "workflow.read")
    with uow() as session:
        run = S.run(engine.get_run(session, run_id))
        results = [S.result(r) for r in session.execute(select(Result).where(Result.run_id == run_id)).scalars()]
    passport_path = results_root() / run_id / "reproducibility-passport.json"
    passport, verification = None, None
    if passport_path.is_file():
        passport_model = ReproducibilityPassport.model_validate(json.loads(passport_path.read_text(encoding="utf-8")))
        passport = passport_model.model_dump(mode="json")
        verification = verify_outputs(passport_model)
    return {"run": run, "results": results, "passport": passport, "output_verification": verification}


@benchmarks.get("")
def list_benchmarks(principal: PrincipalDep) -> dict:
    require(principal, "system.read")
    items = []
    for path in sorted(BENCHMARK_DIR.rglob("*.yaml")):
        items.append(yaml.safe_load(path.read_text(encoding="utf-8")) | {"file": path.relative_to(BENCHMARK_DIR).as_posix()})
    return {"items": items, "count": len(items)}
