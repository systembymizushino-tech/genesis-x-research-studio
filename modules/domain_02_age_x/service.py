"""AGE-X inference service: only registry-eligible, checksum-verified models serve predictions."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from genesis_x_core.contracts import ModelLifecycle
from genesis_x_core.errors import ConflictError, GenesisError
from genesis_x_core.identifiers import new_id
from genesis_x_core.storage.orm import Model
from genesis_x_governance.audit import record_event
from genesis_x_governance.permissions import Principal, require
from genesis_x_models.registry import eligible_for, get_version, latest_eligible_version, verified_artifact_path
from modules.domain_02_age_x import STANDARD_LIMITATIONS, TASK_AGE_STAGE

_ARTIFACT_CACHE: dict[str, dict[str, Any]] = {}


class ScienceExtraMissing(GenesisError):
    code = "science_extra_not_installed"
    http_status = 503


def _load(path, sha: str | None) -> dict[str, Any]:
    try:
        from modules.domain_02_age_x.model import load_artifact
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ScienceExtraMissing("Install the [science] extra (scikit-learn>=1.8, anndata, scipy) to serve AGE-X models.") from exc
    key = sha or str(path)
    if key not in _ARTIFACT_CACHE:
        _ARTIFACT_CACHE.clear()
        _ARTIFACT_CACHE[key] = load_artifact(path)
    return _ARTIFACT_CACHE[key]


def health(session: Session, purpose: str = "research") -> dict[str, Any]:
    version = latest_eligible_version(session, module="aging", task=TASK_AGE_STAGE, purpose=purpose)
    if version is None:
        return {"predictions_enabled": False, "status": "no_eligible_model", "purpose": purpose,
                "message": "No AGE-X model version is evaluated (research) or approved (production). Run the aging.train_stage_classifier workflow."}
    return {"predictions_enabled": True, "status": "ready", "purpose": purpose, "model_version_id": version.id, "lifecycle": version.lifecycle,
            "validation": version.validation, "classes": version.inference_contract.get("classes", [])}


def predict(session: Session, principal: Principal, *, expression: dict[str, float], model_version_id: str | None = None, purpose: str = "research") -> dict[str, Any]:
    require(principal, "predict.run")
    if model_version_id:
        version = get_version(session, model_version_id)
        if not eligible_for(version, purpose):
            raise ConflictError(
                f"Model version is '{version.lifecycle}', which is not eligible for {purpose} inference.", code="model_not_eligible",
                details={"lifecycle": version.lifecycle, "purpose": purpose},
            )
    else:
        version = latest_eligible_version(session, module="aging", task=TASK_AGE_STAGE, purpose=purpose)
        if version is None:
            raise ConflictError("No eligible AGE-X model is registered; no prediction was generated.", code="no_eligible_model", details={"purpose": purpose})
    model = session.get(Model, version.model_id)
    path = verified_artifact_path(version)
    artifact = _load(path, version.artifact_sha256)
    from modules.domain_02_age_x.model import predict_normalized_expression

    prediction = predict_normalized_expression(artifact, expression)
    request_id = new_id("request")
    record_event(session, principal, "aging.predict", "model_version", version.id, details={"request_id": request_id, "purpose": purpose, "n_features": len(expression)})
    lifecycle = ModelLifecycle(version.lifecycle)
    validation = dict(version.validation)
    validation.setdefault("independent_validation", False)
    validation["lifecycle"] = lifecycle.value
    return {
        "request_id": request_id,
        "status": "completed",
        "module": "aging",
        "model_version": f"{model.name}:{version.version}",
        "model_version_id": version.id,
        "prediction": {"label": prediction["label"], "probabilities": prediction["probabilities"]},
        "validation": validation,
        "provenance": {"training_dataset_versions": version.training_data, "artifact_sha256": version.artifact_sha256,
                       "workflow_run_id": version.configuration.get("workflow_run_id")},
        "limitations": list(dict.fromkeys([*STANDARD_LIMITATIONS, *version.limitations])),
    }
