"""Plate protocols as records, and their release through a human approval.

A protocol is stored as an ``Experiment(kind="plate_protocol")``. Its life:

``blocked``  an interlock failed; it can be inspected and dry-run but never released.
``draft``    every interlock passed.
``awaiting_release``  a person asked for release; an approval is pending.
``released`` a reviewer approved it (separation of duties: never the requester, never an agent) and the
             approved fingerprint still matches the protocol.
``rejected`` the reviewer rejected it.

Only a released protocol's script carries a release header. Drafts can be read and dry-run for review.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.contracts import ApprovalDecision
from genesis_x_core.errors import ApprovalRequiredError, ConflictError, NotFoundError, ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import Approval, Experiment
from genesis_x_governance.approvals import is_approved, request_approval
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require
from genesis_x_provenance import utcnow
from modules.domain_22_lab_automation import LIMITATIONS
from modules.domain_22_lab_automation.export import dry_run, to_opentrons
from modules.domain_22_lab_automation.protocol import PlateProtocol, check_protocol
from modules.domain_22_lab_automation.qpcr import build_qpcr_protocol, design_from_experiment

KIND = "plate_protocol"
RELEASE_ACTION = "lab.protocol.release"


def build_from_design(design: dict[str, Any], *, protocol_id: str, title: str, plate_format: str, avoid_edges: bool, seed: int,
                      source: dict[str, Any]) -> tuple[PlateProtocol, dict[str, Any], dict[str, Any]]:
    d = design_from_experiment(design)
    protocol, layout = build_qpcr_protocol(protocol_id=protocol_id, title=title, target_gene=d["target_gene"], groups=d["groups"],
                                           plate_format=plate_format, avoid_edges=avoid_edges, seed=seed,
                                           technical_replicates=d["technical_replicates"], source=source)
    return protocol, layout, check_protocol(protocol)


def summarise_dry_run(result: dict[str, Any], *, steps: int = 0) -> dict[str, Any]:
    keep = {k: v for k, v in result.items() if k not in ("steps",)}
    if steps:
        keep["first_steps"] = result["steps"][:steps]
    return keep


def preview(design: dict[str, Any], *, source: dict[str, Any], title: str, plate_format: str, avoid_edges: bool, seed: int) -> dict[str, Any]:
    """A protocol for a candidate or planned experiment, checked and dry-run, without storing anything."""
    pid = f"preview-{source.get('candidate_id') or source.get('experiment_id')}-{plate_format}-{seed}{'-noedge' if avoid_edges else ''}"
    protocol, layout, checks = build_from_design(design, protocol_id=pid, title=title, plate_format=plate_format, avoid_edges=avoid_edges, seed=seed, source=source)
    sim = dry_run(protocol)
    return {"stored": False, "status": checks["status"], "protocol": protocol.model_dump(mode="json"), "fingerprint": protocol.fingerprint(),
            "checks": checks, "layout": layout, "dry_run": summarise_dry_run(sim, steps=40), "script": to_opentrons(protocol), "limitations": LIMITATIONS}


def create_from_experiment(session: Session, principal: Principal, experiment_id: str, *, plate_format: str, avoid_edges: bool, seed: int) -> Experiment:
    require(principal, "experiment.create")
    source_exp = session.get(Experiment, experiment_id)
    if source_exp is None or source_exp.kind != "experiment":
        raise NotFoundError(f"Planned experiment {experiment_id} not found.")
    if source_exp.status == "concluded":
        raise ConflictError("This experiment is concluded; plan a new one before making a plate for it.")
    pid = new_id("experiment")
    source = {"experiment_id": source_exp.id, "candidate_id": source_exp.design.get("candidate_id"), "claim": source_exp.design.get("claim"),
              "design": source_exp.design.get("design"), "experiment_title": source_exp.title}
    protocol, layout, checks = build_from_design(source_exp.design, protocol_id=pid, title=f"qPCR plate: {source_exp.title}",
                                                 plate_format=plate_format, avoid_edges=avoid_edges, seed=seed, source=source)
    row = Experiment(id=pid, title=protocol.title, protocol_version=protocol.fingerprint()[:16], kind=KIND, status=checks["status"] if checks["passed"] else "blocked",
                     design={"protocol": protocol.model_dump(mode="json"), "fingerprint": protocol.fingerprint(), "checks": checks, "layout": layout,
                             "source_experiment_id": source_exp.id, "dry_runs": [], "created_by": principal.name},
                     controls={"plate_format": plate_format, "avoid_edges": avoid_edges, "seed": seed})
    row.status = "draft" if checks["passed"] else "blocked"
    session.add(row)
    session.flush()
    record_event(session, principal, "lab.protocol.create", "experiment", row.id, details={"from_experiment": source_exp.id, "status": row.status, "fingerprint": protocol.fingerprint()})
    return row


def _get(session: Session, protocol_id: str) -> Experiment:
    row = session.get(Experiment, protocol_id)
    if row is None or row.kind != KIND:
        raise NotFoundError(f"Plate protocol {protocol_id} not found.")
    return row


def protocol_of(row: Experiment) -> PlateProtocol:
    return PlateProtocol.model_validate(row.design["protocol"])


def _sync_decision(session: Session, row: Experiment) -> Approval | None:
    """Reflect a reviewer's rejection on the protocol; approval itself is acted on by release()."""
    approval = session.get(Approval, row.approval_id) if row.approval_id else None
    if approval is not None and row.status == "awaiting_release" and approval.decision == ApprovalDecision.REJECTED:
        row.status = "rejected"
        session.flush()
    return approval


def view(session: Session, row: Experiment, *, full: bool = True) -> dict[str, Any]:
    approval = _sync_decision(session, row)
    design = row.design or {}
    out = {"id": row.id, "title": row.title, "status": row.status, "kind": row.kind, "created_at": row.created_at.isoformat(), "fingerprint": design.get("fingerprint"),
           "source_experiment_id": design.get("source_experiment_id"), "settings": row.controls, "release": design.get("release"),
           "checks_passed": (design.get("checks") or {}).get("passed"), "n_failed_checks": (design.get("checks") or {}).get("n_failed"),
           "dry_runs": design.get("dry_runs", []),
           "approval": None if approval is None else {"id": approval.id, "decision": str(approval.decision), "requested_by": approval.requested_by,
                                                      "approver": approval.approver, "rationale": approval.rationale,
                                                      "decided_at": approval.decided_at.isoformat() if approval.decided_at else None}}
    if full:
        out |= {"protocol": design.get("protocol"), "checks": design.get("checks"), "layout": design.get("layout"), "limitations": LIMITATIONS}
    return out


def list_protocols(session: Session) -> list[Experiment]:
    return list(session.execute(select(Experiment).where(Experiment.kind == KIND).order_by(Experiment.created_at.desc()).limit(100)).scalars())


def run_dry_run(session: Session, principal: Principal, protocol_id: str) -> dict[str, Any]:
    require(principal, "experiment.read")
    row = _get(session, protocol_id)
    protocol = protocol_of(row)
    result = dry_run(protocol, script=to_opentrons(protocol, release=(row.design or {}).get("release")))
    entry = {"at": utcnow().isoformat(), "by": principal.name, "ok": result["ok"], "n_steps": result["n_steps"], "tips_used": result["tips_used"],
             "error": result["error"], "mismatches": len(result["mismatches"])}
    row.design = dict(row.design) | {"dry_runs": [*(row.design or {}).get("dry_runs", []), entry][-20:]}
    session.flush()
    record_event(session, principal, "lab.protocol.dry_run", "experiment", row.id, details={"ok": result["ok"]})
    return result


def request_release(session: Session, principal: Principal, protocol_id: str, reason: str) -> Experiment:
    require(principal, "experiment.create")
    row = _get(session, protocol_id)
    if row.status != "draft":
        raise ConflictError(f"Only a draft protocol can be put forward for release; this one is {row.status}.")
    protocol = protocol_of(row)
    checks = check_protocol(protocol)
    if not checks["passed"]:
        row.status = "blocked"
        row.design = dict(row.design) | {"checks": checks}
        session.flush()
        raise ValidationFailedError("An interlock now fails; the protocol is blocked.", details={"failed": [c["id"] for c in checks["checks"] if not c["passed"]]})
    sim = dry_run(protocol)
    if not sim["ok"]:
        raise ValidationFailedError("The dry run failed; fix the protocol before asking for release.", details={"error": sim["error"], "mismatches": sim["mismatches"][:5]})
    if not reason or len(reason.strip()) < 10:
        raise ValidationFailedError("Say why this protocol should be released (at least 10 characters).")
    approval = request_approval(session, principal, action=RELEASE_ACTION, subject_type=KIND, subject_id=row.id,
                                reasons=[reason.strip(), f"Interlocks passed ({len(checks['checks'])} checks); dry run {sim['n_steps']} steps, {sum(sim['tips_used'].values())} tips."],
                                scope={"fingerprint": protocol.fingerprint(), "title": row.title})
    row.approval_id = approval.id
    row.status = "awaiting_release"
    session.flush()
    record_event(session, principal, "lab.protocol.request_release", "experiment", row.id, details={"approval_id": approval.id})
    return row


def release(session: Session, principal: Principal, protocol_id: str) -> Experiment:
    require(principal, "experiment.create")
    row = _get(session, protocol_id)
    approval = _sync_decision(session, row)
    if row.status == "released":
        return row
    if row.status != "awaiting_release" or approval is None:
        raise ConflictError(f"This protocol is {row.status}; it needs an approved release request.")
    if not is_approved(approval):
        raise ApprovalRequiredError("A reviewer has not approved this release yet.", details={"approval_id": approval.id, "decision": str(approval.decision)})
    protocol = protocol_of(row)
    if (approval.scope or {}).get("fingerprint") != protocol.fingerprint():
        raise ConflictError("The protocol changed after approval; request release again.")
    row.design = dict(row.design) | {"release": {"approval_id": approval.id, "approver": approval.approver, "released_by": principal.name,
                                                 "released_at": utcnow().isoformat(), "fingerprint": protocol.fingerprint()}}
    row.status = "released"
    session.flush()
    record_event(session, principal, "lab.protocol.release", "experiment", row.id, details={"approval_id": approval.id, "approver": approval.approver})
    return row


def script(session: Session, principal: Principal, protocol_id: str) -> dict[str, Any]:
    require(principal, "experiment.read")
    row = _get(session, protocol_id)
    _sync_decision(session, row)
    protocol = protocol_of(row)
    rel = (row.design or {}).get("release") if row.status == "released" else None
    slug = "".join(ch if ch.isalnum() else "-" for ch in protocol.title.lower()).strip("-")[:50]
    return {"status": row.status, "released": rel is not None, "text": to_opentrons(protocol, release=rel),
            "filename": f"{slug}-{row.id[-8:]}{'' if rel else '-DRAFT-NOT-RELEASED'}.py", "fingerprint": protocol.fingerprint()}


def worklist(session: Session, principal: Principal, protocol_id: str) -> list[dict[str, Any]]:
    """The same transfers as a flat list, for review or for pipetting by hand."""
    require(principal, "experiment.read")
    protocol = protocol_of(_get(session, protocol_id))
    return worklist_of(protocol)


def worklist_of(protocol: PlateProtocol) -> list[dict[str, Any]]:
    rows = []
    reagent_at = {(r.location.labware, r.location.well): r.name for r in protocol.reagents}
    for i, b in enumerate(protocol.blocks, start=1):
        for t in b.transfers:
            rows.append({"step": i, "block": b.label, "pipette": b.pipette, "volume_ul": b.volume_ul, "tip": "same tip" if b.tip == "one_per_block" else "new tip",
                         "source": f"{t.source.labware} {t.source.well}", "reagent": reagent_at.get((t.source.labware, t.source.well)),
                         "destination": f"{t.dest.labware} {t.dest.well}", "mix": f"{b.mix_repetitions} x {b.mix_volume_ul:g} uL" if b.mix_repetitions else ""})
    return rows
