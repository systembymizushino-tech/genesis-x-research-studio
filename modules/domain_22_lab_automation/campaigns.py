"""Optimisation campaigns: the optimiser proposes, people run and record.

A campaign is an ``Experiment(kind="optimization_campaign")``. Its design holds the objective, the
parameter ranges, the budget and every suggestion made; each measurement is an ``Observation`` whose
conditions carry the parameter values. The first suggestions come from a Latin hypercube, then from a
Gaussian process with expected improvement. A suggestion is a proposal, never an instruction.
"""
from __future__ import annotations

import math
import re
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.errors import ConflictError, NotFoundError, ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import Experiment, Observation
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require
from genesis_x_provenance import utcnow
from modules.domain_22_lab_automation.optimizer import _scale, _unscale, fit_gp, latin_hypercube, propose

KIND = "optimization_campaign"
MAX_PARAMETERS = 6


def validate_spec(objective: dict[str, Any], parameters: list[dict[str, Any]], budget: int, initial_points: int) -> None:
    problems = []
    if objective.get("direction") not in ("minimize", "maximize"):
        problems.append("objective.direction must be minimize or maximize")
    if not str(objective.get("measurement", "")).strip():
        problems.append("objective.measurement names what is measured")
    if not 1 <= len(parameters) <= MAX_PARAMETERS:
        problems.append(f"between 1 and {MAX_PARAMETERS} parameters")
    names = [str(p.get("name", "")) for p in parameters]
    if len(set(names)) != len(names):
        problems.append("parameter names must be unique")
    for p in parameters:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_ ]{0,40}", str(p.get("name", ""))):
            problems.append(f"parameter name '{p.get('name')}' is not valid")
        try:
            lo, hi = float(p["low"]), float(p["high"])
            if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi):
                problems.append(f"{p.get('name')}: low must be below high")
        except (KeyError, TypeError, ValueError):
            problems.append(f"{p.get('name')}: low and high must be numbers")
    if not 2 <= initial_points <= budget <= 200:
        problems.append("need 2 <= initial_points <= budget <= 200")
    if problems:
        raise ValidationFailedError("The campaign is not well defined.", details={"problems": problems})


def create(session: Session, principal: Principal, *, title: str, objective: dict[str, Any], parameters: list[dict[str, Any]],
           budget: int, initial_points: int, seed: int, description: str = "") -> Experiment:
    require(principal, "experiment.create")
    validate_spec(objective, parameters, budget, initial_points)
    design = {"objective": objective, "parameters": [{"name": str(p["name"]), "low": float(p["low"]), "high": float(p["high"]), "unit": p.get("unit")} for p in parameters],
              "budget": int(budget), "initial_points": int(initial_points), "seed": int(seed), "description": description, "suggestions": [],
              "optimizer": "Latin hypercube start, then a Gaussian process (Matern 5/2, ARD) with expected improvement"}
    e = Experiment(id=new_id("experiment"), title=title, protocol_version="1", design=design, controls={}, status="planned", kind=KIND)
    session.add(e)
    session.flush()
    record_event(session, principal, "lab.campaign.create", "experiment", e.id, details={"parameters": len(parameters), "budget": budget})
    return e


def _get(session: Session, campaign_id: str) -> Experiment:
    e = session.get(Experiment, campaign_id)
    if e is None or e.kind != KIND:
        raise NotFoundError(f"Campaign {campaign_id} not found.")
    return e


def _observations(session: Session, campaign_id: str) -> list[Observation]:
    return list(session.execute(select(Observation).where(Observation.experiment_id == campaign_id).order_by(Observation.recorded_at)).scalars())


def _bounds(design: dict[str, Any]) -> list[tuple[float, float]]:
    return [(p["low"], p["high"]) for p in design["parameters"]]


def _xy(design: dict[str, Any], obs: list[Observation]) -> tuple[np.ndarray, np.ndarray]:
    names = [p["name"] for p in design["parameters"]]
    rows = [o for o in obs if o.quality_status == "passed" and o.value is not None]
    if not rows:
        return np.zeros((0, len(names))), np.zeros(0)
    X = np.asarray([[float((o.conditions or {}).get("params", {})[n]) for n in names] for o in rows])
    sign = -1.0 if design["objective"]["direction"] == "maximize" else 1.0
    return _unscale(X, _bounds(design)), sign * np.asarray([o.value for o in rows], dtype=float)


def suggest(session: Session, principal: Principal, campaign_id: str, *, n: int = 1) -> list[dict[str, Any]]:
    require(principal, "experiment.create")
    e = _get(session, campaign_id)
    design = dict(e.design)
    if e.status == "concluded":
        raise ConflictError("This campaign is closed.")
    obs = _observations(session, campaign_id)
    X, y = _xy(design, obs)
    done_or_pending = len(design["suggestions"])
    remaining = design["budget"] - max(len(y), done_or_pending)
    if remaining <= 0:
        raise ConflictError("The campaign's budget is spent; close it or create a follow-up campaign.", details={"budget": design["budget"]})
    names = [p["name"] for p in design["parameters"]]
    bounds = _bounds(design)
    out = []
    lhs_used = sum(1 for s in design["suggestions"] if s["method"] == "latin_hypercube")
    if len(y) < design["initial_points"] and lhs_used < design["initial_points"]:
        start = latin_hypercube(design["initial_points"], len(names), design["seed"])
        for u in start[lhs_used: lhs_used + min(n, remaining, design["initial_points"] - lhs_used)]:
            out.append({"method": "latin_hypercube", "unit_point": u.tolist()})
    else:
        if len(y) < 2:
            raise ConflictError("Record at least two measurements before the Gaussian process can propose conditions.")
        if n != 1:
            raise ValidationFailedError("After the Latin hypercube start, the optimiser proposes one condition at a time.")
        p = propose(X, y, seed=design["seed"] * 1000 + len(y))
        out.append({"method": "gp_ei", "unit_point": p["x"].tolist(), "expected_improvement": p["expected_improvement"],
                    "predicted_mean": float(np.sign(-1 if design["objective"]["direction"] == "maximize" else 1)) * p["predicted_mean"],
                    "predicted_sd": p["predicted_sd"], "based_on_measurements": int(len(y))})
    made = []
    for s in out:
        values = _scale(np.asarray(s.pop("unit_point")), bounds)
        item = {"index": len(design["suggestions"]) + 1, "params": {nm: float(v) for nm, v in zip(names, values, strict=True)}, **s,
                "suggested_by": principal.name, "suggested_at": utcnow().isoformat(), "status": "proposed"}
        design["suggestions"] = [*design["suggestions"], item]
        made.append(item)
    e.design = design
    e.status = "running"
    session.flush()
    record_event(session, principal, "lab.campaign.suggest", "experiment", e.id, details={"count": len(made), "method": made[0]["method"]})
    return made


def record(session: Session, principal: Principal, campaign_id: str, rows: list[dict[str, Any]]) -> list[Observation]:
    require(principal, "experiment.create")
    e = _get(session, campaign_id)
    if e.status == "concluded":
        raise ConflictError("This campaign is closed.")
    design = dict(e.design)
    names = {p["name"]: p for p in design["parameters"]}
    out = []
    suggestions = {s["index"]: s for s in design["suggestions"]}
    for row in rows:
        params = row.get("params")
        idx = row.get("suggestion_index")
        if params is None and idx in suggestions:
            params = suggestions[idx]["params"]
        if not isinstance(params, dict) or set(params) != set(names):
            raise ValidationFailedError("Each measurement needs a value for every parameter (or a suggestion_index).", details={"parameters": sorted(names)})
        for k, v in params.items():
            if not names[k]["low"] <= float(v) <= names[k]["high"]:
                raise ValidationFailedError(f"{k} = {v} is outside {names[k]['low']}–{names[k]['high']}.")
        value = row.get("value")
        ok = value is not None and math.isfinite(float(value))
        o = Observation(id=new_id("observation"), experiment_id=campaign_id, measurement=design["objective"]["measurement"], value=float(value) if ok else None,
                        unit=design["objective"].get("unit"), quality_status="passed" if ok else "failed_non_finite",
                        conditions={"params": {k: float(v) for k, v in params.items()}, "suggestion_index": idx}, replicate=row.get("replicate"),
                        recorded_by=principal.name, notes=row.get("notes"))
        session.add(o)
        out.append(o)
        if idx in suggestions:
            suggestions[idx] = suggestions[idx] | {"status": "measured"}
    design["suggestions"] = [suggestions[k] for k in sorted(suggestions)]
    e.design = design
    e.status = "running"
    session.flush()
    record_event(session, principal, "lab.campaign.observations", "experiment", e.id, details={"count": len(out)})
    return out


def close(session: Session, principal: Principal, campaign_id: str, reason: str) -> Experiment:
    require(principal, "experiment.create")
    e = _get(session, campaign_id)
    e.design = dict(e.design) | {"closed": {"by": principal.name, "at": utcnow().isoformat(), "reason": reason}}
    e.status = "concluded"
    session.flush()
    record_event(session, principal, "lab.campaign.close", "experiment", e.id, details={"reason": reason})
    return e


def view(session: Session, e: Experiment) -> dict[str, Any]:
    design = e.design or {}
    obs = _observations(session, e.id)
    names = [p["name"] for p in design.get("parameters", [])]
    maximise = design.get("objective", {}).get("direction") == "maximize"
    measurements = [{"id": o.id, "params": (o.conditions or {}).get("params"), "suggestion_index": (o.conditions or {}).get("suggestion_index"), "value": o.value,
                     "quality_status": o.quality_status, "recorded_by": o.recorded_by, "recorded_at": o.recorded_at.isoformat(), "notes": o.notes} for o in obs]
    good = [m for m in measurements if m["quality_status"] == "passed"]
    best_curve, best = [], None
    for m in good:
        if best is None or (m["value"] > best["value"] if maximise else m["value"] < best["value"]):
            best = m
        best_curve.append(best["value"])
    out = {"id": e.id, "title": e.title, "status": e.status, "kind": e.kind, "created_at": e.created_at.isoformat(), "design": design,
           "measurements": measurements, "best": best, "best_so_far": best_curve, "budget_used": len(good), "budget": design.get("budget"),
           "model": None}
    X, y = _xy(design, obs)
    if len(y) >= 3 and best is not None:
        gp = fit_gp(X, y, seed=design.get("seed", 0))
        sign = -1.0 if maximise else 1.0
        anchor = _unscale(np.asarray([[best["params"][n] for n in names]]), _bounds(design))[0]
        slices = []
        grid = np.linspace(0, 1, 41)
        for j, p in enumerate(design["parameters"]):
            pts = np.repeat(anchor[None, :], len(grid), axis=0)
            pts[:, j] = grid
            mu, sd = gp.predict(pts, return_std=True)
            slices.append({"parameter": p["name"], "x": (p["low"] + grid * (p["high"] - p["low"])).tolist(), "mean": (sign * mu).tolist(), "sd": sd.tolist()})
        out["model"] = {"kind": "Gaussian process (Matern 5/2, ARD)", "fitted_on": int(len(y)), "slices_through_best": slices,
                        "note": "Model predictions between measurements; they are not measurements."}
    return out


def list_campaigns(session: Session) -> list[Experiment]:
    return list(session.execute(select(Experiment).where(Experiment.kind == KIND).order_by(Experiment.created_at.desc()).limit(100)).scalars())
