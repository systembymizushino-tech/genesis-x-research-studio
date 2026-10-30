"""Model registry and lifecycle (blueprint section 10).

Registered -> Reproduced -> Evaluated -> Reviewed -> Approved for a defined use
-> Monitored -> Retired/Superseded. Presence in the registry never authorizes
use by itself: inference eligibility is checked against the lifecycle state.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.contracts import ModelLifecycle, ValidationStatus
from genesis_x_core.errors import ConflictError, NotFoundError, PermissionDeniedError, ValidationFailedError
from genesis_x_core.identifiers import new_id
from genesis_x_core.provenance import portable_uri, resolve_uri, sha256_file, utcnow
from genesis_x_core.storage.orm import Model, ModelEvaluation, ModelVersion
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require

L = ModelLifecycle
ALLOWED_TRANSITIONS: dict[ModelLifecycle, set[ModelLifecycle]] = {
    L.REGISTERED: {L.REPRODUCED, L.EVALUATED, L.RETIRED},
    L.REPRODUCED: {L.EVALUATED, L.RETIRED},
    L.EVALUATED: {L.REVIEWED, L.RETIRED},
    L.REVIEWED: {L.APPROVED_FOR_USE, L.EVALUATED, L.RETIRED},
    L.APPROVED_FOR_USE: {L.MONITORED, L.RETIRED, L.SUPERSEDED},
    L.MONITORED: {L.RETIRED, L.SUPERSEDED},
    L.RETIRED: set(),
    L.SUPERSEDED: set(),
}
TRANSITION_PERMISSION = {
    L.REPRODUCED: "model.evaluate",
    L.EVALUATED: "model.evaluate",
    L.REVIEWED: "model.review",
    L.APPROVED_FOR_USE: "model.approve",
    L.MONITORED: "model.approve",
    L.RETIRED: "model.retire",
    L.SUPERSEDED: "model.retire",
}
RESEARCH_ELIGIBLE = {L.EVALUATED, L.REVIEWED, L.APPROVED_FOR_USE, L.MONITORED}
PRODUCTION_ELIGIBLE = {L.APPROVED_FOR_USE, L.MONITORED}


def register_model(session: Session, principal: Principal, data: dict[str, Any]) -> Model:
    require(principal, "model.register")
    existing = session.execute(select(Model).where(Model.name == data["name"])).scalar_one_or_none()
    if existing:
        return existing
    model = Model(id=new_id("model"), name=data["name"], module=data["module"], task=data["task"], intended_use=data["intended_use"], owner=data.get("owner") or principal.name)
    session.add(model)
    session.flush()
    record_event(session, principal, "model.register", "model", model.id, details={"name": model.name})
    return model


def register_version(session: Session, principal: Principal, model_id: str, data: dict[str, Any]) -> ModelVersion:
    require(principal, "model.register")
    model = get_model(session, model_id)
    artifact_path = Path(data["artifact_path"]).expanduser().resolve()
    if not artifact_path.is_file():
        raise ValidationFailedError(f"Model artifact not found: {artifact_path.name}")
    duplicate = session.execute(select(ModelVersion).where(ModelVersion.model_id == model.id, ModelVersion.version == data["version"])).scalar_one_or_none()
    if duplicate:
        raise ConflictError(f"Model {model.name} already has version {data['version']}.")
    version = ModelVersion(
        id=new_id("model_version"),
        model_id=model.id,
        version=data["version"],
        lifecycle=L.REGISTERED,
        artifact_uri=portable_uri(artifact_path),
        artifact_sha256=sha256_file(artifact_path),
        configuration=data.get("configuration") or {},
        training_data=data.get("training_data") or [],
        dependencies=data.get("dependencies") or {},
        inference_contract=data.get("inference_contract") or {},
        validation={"status": ValidationStatus.EXPLORATORY.value, "independent_validation": False, "summary": None},
        limitations=data.get("limitations") or [],
        history=[{"at": utcnow().isoformat(), "by": principal.name, "to": L.REGISTERED.value, "note": "registered"}],
    )
    session.add(version)
    session.flush()
    record_event(session, principal, "model.version.register", "model_version", version.id, details={"model": model.name, "version": version.version})
    return version


def record_evaluation(session: Session, principal: Principal, version_id: str, data: dict[str, Any]) -> ModelEvaluation:
    require(principal, "model.evaluate")
    version = get_version(session, version_id)
    if not data.get("baseline"):
        raise ValidationFailedError("An evaluation must include a baseline comparison.")
    if not data.get("leakage_controls"):
        raise ValidationFailedError("An evaluation must document its leakage controls (e.g. donor-held-out splits).")
    evaluation = ModelEvaluation(
        id=new_id("model_evaluation"),
        model_version_id=version.id,
        protocol=data["protocol"],
        split_strategy=data["split_strategy"],
        leakage_controls=list(data["leakage_controls"]),
        baseline=data["baseline"],
        metrics=data.get("metrics") or {},
        independent=bool(data.get("independent", False)),
        limitations=data.get("limitations") or [],
        workflow_run_id=data.get("workflow_run_id"),
    )
    session.add(evaluation)
    session.flush()
    record_event(session, principal, "model.evaluation.record", "model_version", version.id, details={"evaluation_id": evaluation.id, "independent": evaluation.independent})
    return evaluation


def transition(session: Session, principal: Principal, version_id: str, target: str, *, rationale: str, validation: dict[str, Any] | None = None) -> ModelVersion:
    version = get_version(session, version_id)
    current, goal = ModelLifecycle(version.lifecycle), ModelLifecycle(target)
    if goal not in ALLOWED_TRANSITIONS[current]:
        raise ValidationFailedError(f"Lifecycle transition {current} -> {goal} is not allowed.", details={"allowed": sorted(ALLOWED_TRANSITIONS[current])})
    if principal.is_agent:
        raise PermissionDeniedError("Research agents cannot change model lifecycle state.")
    require(principal, TRANSITION_PERMISSION[goal])
    if not rationale or len(rationale.strip()) < 10:
        raise ValidationFailedError("A lifecycle transition needs a rationale of at least 10 characters.")
    evaluations = session.execute(select(ModelEvaluation).where(ModelEvaluation.model_version_id == version.id)).scalars().all()
    if goal == L.EVALUATED and not evaluations:
        raise ValidationFailedError("Record an evaluation (with baseline and leakage controls) before marking a model evaluated.")
    if goal == L.APPROVED_FOR_USE:
        registrant = next((h["by"] for h in version.history if h.get("to") == L.REGISTERED.value), None)
        if registrant == principal.name:
            raise PermissionDeniedError("Separation of duties: the registrant cannot approve their own model.")
        if not validation or not validation.get("scope"):
            raise ValidationFailedError("Approval must state the validated scope (intended use and population).")
        status = ValidationStatus(validation.get("status", ValidationStatus.VALIDATED_FOR_SCOPE))
        independent = any(e.independent for e in evaluations)
        if status in (ValidationStatus.INDEPENDENTLY_VALIDATED, ValidationStatus.VALIDATED_FOR_SCOPE) and not independent:
            raise ValidationFailedError("Status requires an independent evaluation record; none exists.")
        version.validation = {"status": status.value, "independent_validation": independent, "summary": validation.get("summary"), "scope": validation["scope"]}
    version.lifecycle = goal
    version.history = [*version.history, {"at": utcnow().isoformat(), "by": principal.name, "from": current.value, "to": goal.value, "note": rationale.strip()}]
    session.flush()
    record_event(session, principal, "model.version.transition", "model_version", version.id, details={"from": current.value, "to": goal.value})
    return version


def get_model(session: Session, model_id: str) -> Model:
    model = session.get(Model, model_id)
    if model is None:
        raise NotFoundError(f"Model {model_id} not found.")
    return model


def get_version(session: Session, version_id: str) -> ModelVersion:
    version = session.get(ModelVersion, version_id)
    if version is None:
        raise NotFoundError(f"Model version {version_id} not found.")
    return version


def list_models(session: Session, module: str | None = None) -> list[Model]:
    stmt = select(Model).order_by(Model.created_at)
    if module:
        stmt = stmt.where(Model.module == module)
    return list(session.execute(stmt).scalars())


def eligible_for(version: ModelVersion, purpose: str) -> bool:
    lifecycle = ModelLifecycle(version.lifecycle)
    return lifecycle in (PRODUCTION_ELIGIBLE if purpose == "production" else RESEARCH_ELIGIBLE)


def latest_eligible_version(session: Session, *, module: str, task: str, purpose: str = "research") -> ModelVersion | None:
    stmt = select(ModelVersion).join(Model).where(Model.module == module, Model.task == task).order_by(ModelVersion.created_at.desc())
    for version in session.execute(stmt).scalars():
        if eligible_for(version, purpose):
            return version
    return None


def verified_artifact_path(version: ModelVersion) -> Path:
    """Resolve the artifact and refuse it if its checksum changed since registration."""
    path = resolve_uri(version.artifact_uri)
    if not path.is_file():
        raise ConflictError("Registered model artifact is missing from storage.", code="model_artifact_missing", details={"model_version_id": version.id})
    actual = sha256_file(path)
    if version.artifact_sha256 and actual != version.artifact_sha256:
        raise ConflictError("Model artifact checksum does not match the registry; refusing to load it.", code="artifact_checksum_mismatch", details={"model_version_id": version.id})
    return path
