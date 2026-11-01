"""/api/v1/quantum: Quantum Advantage Verification Suite (Domain I)."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.dependencies import PrincipalDep, UowDep
from genesis_x_core.errors import ValidationFailedError
from genesis_x_governance.permissions import require
from modules.domain_09_quantum_research import CHEMICAL_ACCURACY, LIMITATIONS
from modules.domain_09_quantum_research.service import latest_report

router = APIRouter(prefix="/quantum", tags=["quantum"])


@router.get("/molecules")
def molecules(principal: PrincipalDep) -> dict:
    from modules.domain_09_quantum_research.chemistry import MOLECULES

    require(principal, "workflow.read")
    return {"items": [{"id": k, "title": v["title"], "charge": v["charge"], "default_bond_length": v["default_r"]} for k, v in MOLECULES.items()],
            "chemical_accuracy_hartree": CHEMICAL_ACCURACY, "limitations": LIMITATIONS}


@router.get("/report")
def report(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "workflow.read")
    with uow() as session:
        loaded = latest_report(session)
    if loaded is None:
        return {"available": False, "message": "No quantum report yet. Run: genesis-x run quantum.advantage_verification"}
    return {"available": True, **loaded}


@router.get("/compute")
def compute(principal: PrincipalDep, molecule: str = "H2", r: float = Query(0.74, gt=0.2, le=4.0)) -> dict:
    """One benchmark on demand (well under a second for these molecules): classical baselines, simulated VQE and the verdict."""
    from modules.domain_09_quantum_research.chemistry import MOLECULES, benchmark, shot_noise

    require(principal, "workflow.read")
    if molecule not in MOLECULES:
        raise ValidationFailedError(f"Unknown molecule '{molecule}'.", details={"choose_from": sorted(MOLECULES)})
    b = benchmark(molecule, r)
    return b | {"shot_noise": shot_noise(b["one_norm"]), "limitations": LIMITATIONS}
