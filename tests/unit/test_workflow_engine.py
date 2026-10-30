import pytest

from genesis_x_core.errors import PermissionDeniedError, ValidationFailedError
from genesis_x_core.storage.db import session_scope
from genesis_x_governance.approvals import decide
from genesis_x_workflows import engine
from genesis_x_workflows.definitions import StepDef, WorkflowDef, register_workflow
from tests.conftest import ALICE, BOB, DAVE

CALLS: dict[str, int] = {}


def _ok(name):
    def step(ctx):
        CALLS[name] = CALLS.get(name, 0) + 1
        return {"step": name, "upstream": sorted(ctx.upstream)}
    return step


def _flaky(ctx):
    CALLS["flaky"] = CALLS.get("flaky", 0) + 1
    if CALLS["flaky"] < 2:
        raise RuntimeError("transient failure")
    return {"ok": True}


def _boom(ctx):
    raise ValueError("deterministic failure")


@pytest.fixture(autouse=True)
def _register(roots):
    CALLS.clear()
    register_workflow(WorkflowDef("test.linear", "1.0", "linear", "test", steps=(StepDef("a", _ok("a")), StepDef("b", _ok("b"), depends_on=("a",)))))
    register_workflow(WorkflowDef("test.retry", "1.0", "retry", "test", steps=(StepDef("flaky", _flaky, max_retries=2),)))
    register_workflow(WorkflowDef("test.fail", "1.0", "fail", "test", steps=(StepDef("a", _ok("a")), StepDef("boom", _boom, depends_on=("a",)), StepDef("c", _ok("c"), depends_on=("boom",)))))
    register_workflow(WorkflowDef("test.gated_step", "1.0", "gated", "test", steps=(StepDef("prep", _ok("prep")), StepDef("lab", _ok("lab"), depends_on=("prep",), requires_approval=True))))
    register_workflow(WorkflowDef("test.consequential", "1.0", "costly", "test", consequential=True, steps=(StepDef("x", _ok("x")),)))
    register_workflow(WorkflowDef("test.needs_input", "1.0", "inputs", "test", required_inputs={"dataset_version_id": "x"}, steps=(StepDef("x", _ok("x")),)))


def _submit(factory, wf, principal=ALICE, **kw):
    with session_scope(factory) as s:
        return engine.submit(s, principal, wf, inputs=kw.pop("inputs", {}), **kw).id


def _state(factory, run_id):
    with session_scope(factory) as s:
        run = engine.get_run(s, run_id)
        return run.state, {st.step_id: st.state for st in run.steps}, run


def test_dag_validation_rejects_cycles_and_unknown_dependencies():
    with pytest.raises(ValueError, match="cycle"):
        register_workflow(WorkflowDef("bad.cycle", "1", "x", "t", steps=(StepDef("a", _boom, depends_on=("b",)), StepDef("b", _boom, depends_on=("a",)))))
    with pytest.raises(ValueError, match="unknown"):
        register_workflow(WorkflowDef("bad.dep", "1", "x", "t", steps=(StepDef("a", _boom, depends_on=("zzz",)),)))


def test_linear_run_succeeds_and_passes_upstream_outputs(factory):
    run_id = _submit(factory, "test.linear")
    assert engine.run_pending(factory) == [(run_id, "succeeded")]
    state, steps, run = _state(factory, run_id)
    assert steps == {"a": "succeeded", "b": "succeeded"}
    assert run.outputs["final"] == {"step": "b", "upstream": ["a"]}
    assert run.provenance["code"] and run.provenance["environment"]["python"]


def test_retries_then_success(factory):
    run_id = _submit(factory, "test.retry")
    engine.run_pending(factory)
    state, _, run = _state(factory, run_id)
    assert state == "succeeded" and run.steps[0].attempts == 2


def test_failure_stops_downstream_steps_and_resume_skips_completed(factory):
    run_id = _submit(factory, "test.fail")
    engine.run_pending(factory)
    state, steps, run = _state(factory, run_id)
    assert state == "failed" and steps == {"a": "succeeded", "boom": "failed", "c": "queued"}
    assert run.error["step_id"] == "boom" and "deterministic failure" in run.error["message"]
    assert CALLS["a"] == 1


def test_step_approval_gate_pauses_until_a_different_person_approves(factory):
    run_id = _submit(factory, "test.gated_step")
    engine.run_pending(factory)
    state, steps, _ = _state(factory, run_id)
    assert state == "requires_approval" and steps["prep"] == "succeeded" and "lab" not in CALLS
    with session_scope(factory) as s:
        from genesis_x_core.storage.orm import Approval

        approval = s.query(Approval).filter_by(subject_type="workflow_step").one()
        with pytest.raises(PermissionDeniedError):
            decide(s, ALICE, approval.id, approve=True, rationale="I approve my own run")
        decide(s, BOB, approval.id, approve=True, rationale="Lab safety and cost checked.")
    engine.run_pending(factory)
    state, steps, _ = _state(factory, run_id)
    assert state == "succeeded" and CALLS["prep"] == 1 and CALLS["lab"] == 1


def test_consequential_workflow_requires_run_approval_and_rejection_cancels(factory):
    run_id = _submit(factory, "test.consequential", principal=DAVE)
    state, _, run = _state(factory, run_id)
    assert state == "requires_approval" and run.approval_id
    with session_scope(factory) as s:
        decide(s, BOB, run.approval_id, approve=False, rationale="Not justified by the evidence yet.")
    engine.run_pending(factory)
    state, _, run = _state(factory, run_id)
    assert state == "cancelled" and run.error["code"] == "approval_rejected"


def test_cancel_queued_run_and_idempotent_submission(factory):
    first = _submit(factory, "test.linear", idempotency_key="k1")
    assert _submit(factory, "test.linear", idempotency_key="k1") == first
    with session_scope(factory) as s:
        assert engine.cancel(s, ALICE, first).state == "cancelled"
    assert engine.run_pending(factory) == []


def test_missing_inputs_and_policy_denial(factory):
    with pytest.raises(ValidationFailedError, match="Missing required inputs"):
        _submit(factory, "test.needs_input")
    with session_scope(factory) as s, pytest.raises(PermissionDeniedError):
        engine.submit(s, ALICE, "test.linear", inputs={}, dataset_permitted_uses=[["teaching"]])


def test_rerun_reuses_inputs_and_links_original(factory):
    run_id = _submit(factory, "test.linear", inputs={"note": "x"})
    engine.run_pending(factory)
    with session_scope(factory) as s:
        new = engine.rerun(s, ALICE, run_id)
        assert new.inputs == {"note": "x"} and new.provenance["rerun_of"] == run_id
