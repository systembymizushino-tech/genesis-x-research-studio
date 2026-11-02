"""/api/v1/lab: Domain 22, the Human-Supervised Self-Driving Lab Controller.

Plate protocols with interlocks, randomised layouts, Opentrons export and a simulated dry run; release
only through a reviewer's approval; optimisation campaigns and the optimiser's benchmark. No route here
drives an instrument.
"""
from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import Field
from sqlalchemy import select

from app.dependencies import PrincipalDep, UowDep
from app.schemas.requests import Body
from genesis_x_core.errors import NotFoundError, ValidationFailedError
from genesis_x_core.storage.orm import Experiment, Result
from genesis_x_governance.permissions import require
from modules.domain_08_experimental_science import service as experiments_service
from modules.domain_22_lab_automation import LIMITATIONS
from modules.domain_22_lab_automation import campaigns as C
from modules.domain_22_lab_automation import service as P
from modules.domain_22_lab_automation.config import settings
from modules.domain_22_lab_automation.export import dry_run as run_dry
from modules.domain_22_lab_automation.export import to_opentrons
from modules.domain_22_lab_automation.optimizer import FUNCTIONS, optimise
from modules.domain_22_lab_automation.workflows import RESULT_TYPE

router = APIRouter(prefix="/lab", tags=["lab"])
Format = Literal["96", "384"]


@router.get("/status")
def status(principal: PrincipalDep, uow: UowDep) -> dict:
    """What the controller can do, what it is configured for, and how many protocols and campaigns exist."""
    require(principal, "experiment.read")
    cfg = settings()
    with uow() as session:
        protocols = P.list_protocols(session)
        campaigns = C.list_campaigns(session)
    by_status: dict[str, int] = {}
    for row in protocols:
        by_status[row.status] = by_status.get(row.status, 0) + 1
    return {"robot": cfg["robot"], "api_level": cfg["api_level"], "drives_instruments": False, "protocols": len(protocols), "protocols_by_status": by_status,
            "campaigns": len(campaigns), "limitations": LIMITATIONS}


@router.get("/instruments")
def instruments(principal: PrincipalDep) -> dict:
    """The simulated OT-2's pipettes, labware, modules and deck slots that the interlocks check against."""
    require(principal, "experiment.read")
    cfg = settings()
    return {"robot": cfg["robot"], "api_level": cfg["api_level"], "pipettes": cfg["pipettes"], "labware": cfg["labware"], "modules": cfg["modules"],
            "deck_slots": cfg["deck_slots"], "qpcr": cfg["qpcr"], "note": "Configured limits from labware definitions; no instrument is connected."}


@router.get("/plates/preview")
def plate_preview(principal: PrincipalDep, uow: UowDep, candidate_id: str | None = None, experiment_id: str | None = None, plate_format: Format = "96",
                  avoid_edges: bool = False, seed: int = 42) -> dict:
    """A qPCR plate for a ranked candidate (or a planned experiment), checked and dry-run. Nothing is stored."""
    require(principal, "experiment.read")
    with uow() as session:
        if experiment_id:
            e = session.get(Experiment, experiment_id)
            if e is None or e.kind != "experiment":
                raise NotFoundError(f"Planned experiment {experiment_id} not found.")
            design, source, title = e.design, {"experiment_id": e.id, "candidate_id": e.design.get("candidate_id"), "claim": e.design.get("claim")}, e.title
        else:
            ranking = experiments_service.ranking(session, None)
            if ranking is None:
                raise NotFoundError("No experiment-value ranking yet (Domain 08), so there is no candidate to make a plate for.")
            qpcr = [c for c in ranking["candidates"] if c["kind"] == "qpcr_age_comparison"]
            cand = next((c for c in qpcr if c["id"] == candidate_id), None) if candidate_id else (qpcr[0] if qpcr else None)
            if cand is None:
                raise NotFoundError(f"No qPCR candidate '{candidate_id}' in ranking {ranking['result_id']}.")
            design, source, title = cand, {"candidate_id": cand["id"], "ranking_result_id": ranking["result_id"], "claim": cand["claim"]}, cand["title"]
            source["candidates"] = [{"id": c["id"], "gene": c.get("gene"), "rank": c["rank"]} for c in qpcr]
    return P.preview(design, source=source, title=f"qPCR plate: {title}", plate_format=plate_format, avoid_edges=avoid_edges, seed=seed)


class ProtocolCreate(Body):
    experiment_id: str = Field(description="A planned Domain 08 qPCR experiment.")
    plate_format: Format = "96"
    avoid_edges: bool = False
    seed: int = Field(default=42, ge=0, le=2**31 - 1)


@router.get("/protocols")
def list_protocols(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "experiment.read")
    with uow() as session:
        items = [P.view(session, row, full=False) for row in P.list_protocols(session)]
    return {"items": items, "count": len(items)}


@router.post("/protocols", status_code=201)
def create_protocol(body: ProtocolCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    """Generate, check and store a qPCR plate protocol for a planned experiment."""
    with uow() as session:
        row = P.create_from_experiment(session, principal, body.experiment_id, plate_format=body.plate_format, avoid_edges=body.avoid_edges, seed=body.seed)
        return P.view(session, row)


@router.get("/protocols/{protocol_id}")
def get_protocol(protocol_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "experiment.read")
    with uow() as session:
        return P.view(session, P._get(session, protocol_id))


@router.get("/protocols/{protocol_id}/simulate")
def simulate(protocol_id: str, principal: PrincipalDep, uow: UowDep, steps: int = 60) -> dict:
    """The same dry run as POST .../dry-run, for viewing: nothing is recorded on the protocol."""
    require(principal, "experiment.read")
    with uow() as session:
        row = P._get(session, protocol_id)
        protocol = P.protocol_of(row)
        release = (row.design or {}).get("release") if row.status == "released" else None
    return P.summarise_dry_run(run_dry(protocol, script=to_opentrons(protocol, release=release)), steps=max(0, min(steps, 2000)))


@router.post("/protocols/{protocol_id}/dry-run")
def dry_run(protocol_id: str, principal: PrincipalDep, uow: UowDep, steps: int = 60) -> dict:
    """Run the exported script on the simulated robot and compare the plate it fills with the plan."""
    with uow() as session:
        result = P.run_dry_run(session, principal, protocol_id)
    return P.summarise_dry_run(result, steps=max(0, min(steps, 2000)))


@router.get("/protocols/{protocol_id}/script")
def protocol_script(protocol_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    """The Opentrons script. Drafts are marked DRAFT: NOT RELEASED; only a released protocol carries its release header."""
    with uow() as session:
        return P.script(session, principal, protocol_id)


@router.get("/protocols/{protocol_id}/worklist")
def protocol_worklist(protocol_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        rows = P.worklist(session, principal, protocol_id)
    return {"items": rows, "count": len(rows)}


class ReleaseRequest(Body):
    reason: str = Field(min_length=10, max_length=2000)


@router.post("/protocols/{protocol_id}/request-release")
def request_release(protocol_id: str, body: ReleaseRequest, principal: PrincipalDep, uow: UowDep) -> dict:
    """Ask a reviewer to approve release. The requester can never approve it (separation of duties)."""
    with uow() as session:
        row = P.request_release(session, principal, protocol_id, body.reason)
        return P.view(session, row, full=False)


@router.post("/protocols/{protocol_id}/release")
def release(protocol_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    """Release an approved protocol, if the approved fingerprint still matches."""
    with uow() as session:
        row = P.release(session, principal, protocol_id)
        return P.view(session, row, full=False)


# --- Campaigns ----------------------------------------------------------------------------------

class Parameter(Body):
    name: str = Field(min_length=1, max_length=40)
    low: float
    high: float
    unit: str | None = None


class Objective(Body):
    measurement: str = Field(min_length=1, max_length=120)
    unit: str | None = None
    direction: Literal["minimize", "maximize"]


class CampaignCreate(Body):
    title: str = Field(min_length=3, max_length=200)
    description: str = ""
    objective: Objective
    parameters: list[Parameter] = Field(min_length=1, max_length=C.MAX_PARAMETERS)
    budget: int = Field(default=20, ge=2, le=200)
    initial_points: int = Field(default=5, ge=2, le=200)
    seed: int = Field(default=42, ge=0, le=2**31 - 1)


class SuggestBody(Body):
    n: int = Field(default=1, ge=1, le=20)


class Measurement(Body):
    params: dict[str, float] | None = None
    suggestion_index: int | None = None
    value: float | None
    replicate: int | None = None
    notes: str | None = None


class MeasurementsIn(Body):
    items: list[Measurement] = Field(min_length=1, max_length=500)


class CloseBody(Body):
    reason: str = Field(min_length=3, max_length=500)


@router.get("/campaigns")
def list_campaigns(principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "experiment.read")
    with uow() as session:
        items = [{"id": e.id, "title": e.title, "status": e.status, "created_at": e.created_at.isoformat(), "objective": e.design.get("objective"),
                  "parameters": [p["name"] for p in e.design.get("parameters", [])], "budget": e.design.get("budget"),
                  "suggestions": len(e.design.get("suggestions", []))} for e in C.list_campaigns(session)]
    return {"items": items, "count": len(items)}


@router.post("/campaigns", status_code=201)
def create_campaign(body: CampaignCreate, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        e = C.create(session, principal, title=body.title, objective=body.objective.model_dump(), parameters=[p.model_dump() for p in body.parameters],
                     budget=body.budget, initial_points=body.initial_points, seed=body.seed, description=body.description)
        return C.view(session, e)


@router.get("/campaigns/{campaign_id}")
def get_campaign(campaign_id: str, principal: PrincipalDep, uow: UowDep) -> dict:
    require(principal, "experiment.read")
    with uow() as session:
        return C.view(session, C._get(session, campaign_id))


@router.post("/campaigns/{campaign_id}/suggest")
def suggest(campaign_id: str, body: SuggestBody, principal: PrincipalDep, uow: UowDep) -> dict:
    """The next condition(s) to try: Latin hypercube first, then the Gaussian process. A proposal, not an instruction."""
    with uow() as session:
        made = C.suggest(session, principal, campaign_id, n=body.n)
        return {"suggestions": made, "campaign": C.view(session, C._get(session, campaign_id))}


@router.post("/campaigns/{campaign_id}/observations", status_code=201)
def record(campaign_id: str, body: MeasurementsIn, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        rows = C.record(session, principal, campaign_id, [m.model_dump() for m in body.items])
        return {"recorded": len(rows), "campaign": C.view(session, C._get(session, campaign_id))}


@router.post("/campaigns/{campaign_id}/close")
def close(campaign_id: str, body: CloseBody, principal: PrincipalDep, uow: UowDep) -> dict:
    with uow() as session:
        return C.view(session, C.close(session, principal, campaign_id, body.reason))


# --- Optimiser: benchmark report and a sandbox on test functions --------------------------------

@router.get("/benchmark")
def benchmark_report(principal: PrincipalDep, uow: UowDep) -> dict:
    """The newest lab.optimizer_benchmark report."""
    from genesis_x_provenance import resolve_uri

    require(principal, "workflow.read")
    with uow() as session:
        for row in session.execute(select(Result).where(Result.result_type == RESULT_TYPE).order_by(Result.created_at.desc()).limit(10)).scalars():
            try:
                path = resolve_uri(row.payload_uri)
            except ValueError:
                continue
            if path.is_file():
                return {"available": True, "result_id": row.id, "run_id": row.run_id, "created_at": row.created_at.isoformat(),
                        **json.loads(path.read_text(encoding="utf-8"))}
    return {"available": False, "message": "No optimiser benchmark yet. Run: genesis-x run lab.optimizer_benchmark"}


@router.get("/sandbox/surface")
def sandbox_surface(principal: PrincipalDep, function: Literal["branin", "hartmann3"] = "branin", resolution: int = 41) -> dict:
    """A test function on a grid (2-D; Hartmann-3 sliced at the third coordinate of its minimum), for display."""
    import numpy as np

    require(principal, "system.read")
    spec = FUNCTIONS[function]
    n = max(5, min(int(resolution), 81))
    (x0, x1), (y0, y1) = spec["bounds"][0], spec["bounds"][1]
    xs, ys = np.linspace(x0, x1, n), np.linspace(y0, y1, n)
    z = [[spec["f"](np.array([x, y]) if function == "branin" else np.array([x, y, 0.852547])) for x in xs] for y in ys]
    return {"function": function, "label": spec["label"], "x": xs.tolist(), "y": ys.tolist(), "z": z, "known_minimum": spec["minimum"],
            "note": "An analytic test function, not laboratory data." + (" Third coordinate fixed at 0.8525." if function == "hartmann3" else "")}


@router.get("/sandbox/run")
def sandbox_run(principal: PrincipalDep, function: Literal["branin", "hartmann3"] = "branin", method: Literal["gp_ei", "random"] = "gp_ei",
                budget: int = Query(default=20, ge=4, le=40), initial_points: int = Query(default=5, ge=2, le=20), seed: int = Query(default=7, ge=0, le=10_000)) -> dict:
    """Run the optimiser on a test function and return every evaluation, to watch how it searches. Computes; stores nothing."""
    require(principal, "system.read")
    if initial_points > budget:
        raise ValidationFailedError("initial_points cannot exceed the budget.")
    spec = FUNCTIONS[function]
    run = optimise(spec["f"], spec["bounds"], budget=budget, initial=initial_points, seed=seed, method=method, candidates=1000)
    return {"function": function, "label": spec["label"], "known_minimum": spec["minimum"], "bounds": spec["bounds"], "initial_points": initial_points, **run,
            "regret": [b - spec["minimum"] for b in run["best_so_far"]], "note": "Synthetic: the platform evaluates an analytic function, not an experiment."}
