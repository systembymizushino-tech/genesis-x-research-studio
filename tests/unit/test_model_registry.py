import pytest

from genesis_x_core.errors import ConflictError, PermissionDeniedError, ValidationFailedError
from genesis_x_core.storage.db import session_scope
from genesis_x_models import registry
from tests.conftest import ALICE, BOB, CAROL, DAVE

EVAL = {"protocol": "donor held-out", "split_strategy": "one donor per class", "leakage_controls": ["donor split"], "baseline": {"name": "majority", "accuracy": 0.33}, "metrics": {"accuracy": 0.6}}


@pytest.fixture
def version_id(factory, roots):
    artifact = roots["artifacts"] / "m.joblib"
    artifact.write_bytes(b"weights")
    with session_scope(factory) as s:
        model = registry.register_model(s, ALICE, {"name": "toy", "module": "aging", "task": "aging_stage", "intended_use": "research testing only"})
        return registry.register_version(s, ALICE, model.id, {"version": "1", "artifact_path": str(artifact)}).id


def test_lifecycle_requires_evaluation_and_follows_allowed_transitions(factory, version_id):
    with session_scope(factory) as s:
        with pytest.raises(ValidationFailedError, match="Record an evaluation"):
            registry.transition(s, ALICE, version_id, "evaluated", rationale="no evaluation yet!")
        with pytest.raises(ValidationFailedError, match="not allowed"):
            registry.transition(s, CAROL, version_id, "approved_for_use", rationale="skipping review steps")
        with pytest.raises(ValidationFailedError, match="baseline"):
            registry.record_evaluation(s, ALICE, version_id, EVAL | {"baseline": {}})
        registry.record_evaluation(s, ALICE, version_id, EVAL)
        v = registry.transition(s, ALICE, version_id, "evaluated", rationale="internal evaluation recorded")
        assert registry.eligible_for(v, "research") and not registry.eligible_for(v, "production")


def test_approval_needs_reviewer_scope_and_honest_validation_status(factory, version_id):
    with session_scope(factory) as s:
        registry.record_evaluation(s, ALICE, version_id, EVAL)
        registry.transition(s, ALICE, version_id, "evaluated", rationale="internal evaluation recorded")
        with pytest.raises(PermissionDeniedError):
            registry.transition(s, ALICE, version_id, "reviewed", rationale="reviewing my own model")
        with pytest.raises(PermissionDeniedError):
            registry.transition(s, DAVE, version_id, "reviewed", rationale="agent reviewing a model")
        registry.transition(s, BOB, version_id, "reviewed", rationale="limitations and leakage controls reviewed")
        with pytest.raises(ValidationFailedError, match="scope"):
            registry.transition(s, BOB, version_id, "approved_for_use", rationale="approve without scope")
        with pytest.raises(ValidationFailedError, match="independent evaluation"):
            registry.transition(s, BOB, version_id, "approved_for_use", rationale="claiming validation", validation={"scope": "mouse liver", "status": "validated_for_scope"})
        v = registry.transition(s, BOB, version_id, "approved_for_use", rationale="approved for internal research use",
                                validation={"scope": "mouse liver scRNA-seq, research use", "status": "internally_validated"})
        assert v.validation["independent_validation"] is False and registry.eligible_for(v, "production")


def test_registrant_cannot_approve_and_tampered_artifact_is_refused(factory, version_id, roots):
    with session_scope(factory) as s:
        registry.record_evaluation(s, CAROL, version_id, EVAL)
        registry.transition(s, CAROL, version_id, "evaluated", rationale="internal evaluation recorded")
        registry.transition(s, CAROL, version_id, "reviewed", rationale="reviewed by the admin account")
        v = registry.get_version(s, version_id)
        v.history = [{"to": "registered", "by": "carol"}]
        with pytest.raises(PermissionDeniedError, match="registrant"):
            registry.transition(s, CAROL, version_id, "approved_for_use", rationale="approving my own", validation={"scope": "x", "status": "internally_validated"})
        assert registry.verified_artifact_path(v).name == "m.joblib"
        (roots["artifacts"] / "m.joblib").write_bytes(b"tampered")
        with pytest.raises(ConflictError, match="checksum"):
            registry.verified_artifact_path(v)
