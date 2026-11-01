"""End to end: dataset -> QC -> training workflow -> registry -> review/approval -> prediction -> evidence -> audit.

Verifies that provenance, outputs and the audit trail are complete.
"""
from tests.support import assert_result_schemas, auth


def _ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def test_full_research_flow(client, h5ad_path, roots):
    A, B, C = auth("alice"), auth("bob"), auth("carol")

    ds = _ok(client.post("/api/v1/datasets", headers=A | {"Idempotency-Key": "ds-1"}, json={
        "name": "synthetic-liver", "source": "unit-test generator", "organism": "Mus musculus", "tissue": "liver", "assay": "synthetic", "license": "CC0-1.0"}), 201)
    again = _ok(client.post("/api/v1/datasets", headers=A | {"Idempotency-Key": "ds-1"}, json={
        "name": "synthetic-liver", "source": "unit-test generator", "organism": "Mus musculus", "tissue": "liver", "assay": "synthetic", "license": "CC0-1.0"}), 201)
    assert again["id"] == ds["id"]
    reused = client.post("/api/v1/datasets", headers=A | {"Idempotency-Key": "ds-1"}, json={"name": "other-dataset", "source": "another source", "license": "CC0-1.0"})
    assert reused.status_code == 409

    version = _ok(client.post(f"/api/v1/datasets/{ds['id']}/versions", headers=A, json={"version": "2026-10-30", "path": str(h5ad_path)}), 201)
    assert version["uri"] == "data://synthetic-liver.h5ad" and version["checksum_sha256"]
    assert _ok(client.post(f"/api/v1/datasets/versions/{version['id']}/verify", headers=A))["verified"] is True

    qc = _ok(client.post(f"/api/v1/datasets/versions/{version['id']}/qc", headers=A, json={}), 202)
    assert qc["state"] == "succeeded", qc

    no_model = client.post("/api/v1/aging/predict", headers=A, json={"expression": {"Gene0": 1.0}})
    assert no_model.status_code == 409 and no_model.json()["error"]["code"] == "no_eligible_model"

    run = _ok(client.post("/api/v1/workflows/runs", headers=A, json={
        "workflow_id": "aging.train_stage_classifier", "inputs": {"dataset_version_id": version["id"]},
        "parameters": {"max_features": 10, "seed": 3, "model_version": "test-1"}}), 202)
    assert run["state"] == "succeeded", run.get("error")
    assert assert_result_schemas(client, run["id"]) >= 2  # QC and training reports match their module schemas
    assert [s["state"] for s in run["steps"]] == ["succeeded"] * 3
    version_id = run["outputs"]["final"]["model_version_id"]

    mv = _ok(client.get(f"/api/v1/models/versions/{version_id}", headers=A))
    assert mv["lifecycle"] == "evaluated" and mv["validation"]["status"] == "exploratory"
    assert mv["artifact_uri"].startswith("artifacts://") and mv["training_data"] == [version["id"]]
    evaluations = _ok(client.get(f"/api/v1/models/versions/{version_id}/evaluations", headers=A))["items"]
    assert evaluations[0]["baseline"]["name"] == "majority_class" and evaluations[0]["independent"] is False

    report = _ok(client.get(f"/api/v1/reports/runs/{run['id']}", headers=A))
    assert report["passport"]["inputs"][0]["sha256"] == version["checksum_sha256"]
    assert report["output_verification"] and all(item["match"] for item in report["output_verification"])
    assert "Biological age" in report["passport"]["does_not_establish"]

    features = run["outputs"]["steps"]["train_and_evaluate"]["report"]
    assert features["donor_level_metrics"]["accuracy"] == 1.0
    expression = {f"Gene{i}": 0.0 for i in range(60)} | {"Gene4": 12.0, "Gene5": 12.0}
    pred = _ok(client.post("/api/v1/aging/predict", headers=A, json={"expression": expression}))
    assert pred["module"] == "aging" and pred["model_version_id"] == version_id
    assert pred["validation"] == {"status": "exploratory", "independent_validation": False, "summary": None, "lifecycle": "evaluated"}
    assert "Not a clinical prediction." in pred["limitations"]
    assert pred["provenance"]["training_dataset_versions"] == [version["id"]]

    production = client.post("/api/v1/aging/predict", headers=A, json={"expression": expression, "purpose": "production"})
    assert production.status_code == 409

    assert client.post(f"/api/v1/models/versions/{version_id}/transition", headers=A, json={"target": "reviewed", "rationale": "reviewing my own model"}).status_code == 403
    _ok(client.post(f"/api/v1/models/versions/{version_id}/transition", headers=B, json={"target": "reviewed", "rationale": "Leakage controls and limitations reviewed."}))
    approved = _ok(client.post(f"/api/v1/models/versions/{version_id}/transition", headers=B, json={
        "target": "approved_for_use", "rationale": "Approved for internal research on synthetic data.",
        "validation": {"scope": "synthetic test data only", "status": "internally_validated"}}))
    assert approved["validation"]["status"] == "internally_validated" and approved["validation_scope"] == "synthetic test data only"
    assert _ok(client.post("/api/v1/aging/predict", headers=A, json={"expression": expression, "purpose": "production"}))["validation"]["lifecycle"] == "approved_for_use"

    claim = _ok(client.post("/api/v1/evidence/claims", headers=A, json={
        "statement": "Genes 4-5 separate the oldest stage from younger stages in this dataset.", "claim_type": "association",
        "context": {"organism": "Mus musculus", "tissue": "liver"}}), 201)
    src = _ok(client.post("/api/v1/evidence/sources", headers=A, json={"source_type": "model_output", "citation": f"workflow run {run['id']}", "independence_group": "synthetic-liver", "dataset_version_id": version["id"]}), 201)
    linked = _ok(client.post(f"/api/v1/evidence/claims/{claim['id']}/links", headers=A, json={"source_id": src["id"], "relation": "supports"}), 201)
    assert linked["assessment"]["max_supported"] == "E1"
    assert client.post(f"/api/v1/evidence/claims/{claim['id']}/promote", headers=B, json={"target": "E2", "rationale": "only one source group"}).status_code == 422
    assert _ok(client.post(f"/api/v1/evidence/claims/{claim['id']}/promote", headers=A, json={"target": "E1", "rationale": "Computational support recorded."}))["maturity"] == "E1"

    verify = _ok(client.get("/api/v1/governance/audit/verify", headers=C))
    assert verify["valid"] is True and verify["events_checked"] > 10
    ops = {e["operation"] for e in _ok(client.get("/api/v1/governance/audit?limit=500", headers=C))["items"]}
    assert {"dataset.register", "workflow.submit", "model.version.register", "model.version.transition", "aging.predict", "evidence.claim.promote"} <= ops


def test_tampered_model_artifact_is_refused(client, h5ad_path, roots):
    A = auth("alice")
    ds = _ok(client.post("/api/v1/datasets", headers=A, json={"name": "tamper", "source": "test", "license": "CC0-1.0"}), 201)
    version = _ok(client.post(f"/api/v1/datasets/{ds['id']}/versions", headers=A, json={"version": "1", "path": str(h5ad_path)}), 201)
    run = _ok(client.post("/api/v1/workflows/runs", headers=A, json={"workflow_id": "aging.train_stage_classifier", "inputs": {"dataset_version_id": version["id"]},
                                                                     "parameters": {"max_features": 10, "model_version": "tamper-1"}}), 202)
    artifact = next((roots["artifacts"] / "age_x").glob("*tamper-1*"))
    artifact.write_bytes(artifact.read_bytes() + b"x")
    r = client.post("/api/v1/aging/predict", headers=A, json={"expression": {f"Gene{i}": 1.0 for i in range(60)}, "model_version_id": run["outputs"]["final"]["model_version_id"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "artifact_checksum_mismatch"


def test_experiment_simulation_fails_closed(client):
    spec = {"experiment_id": "GX-EMU-LIVER-SEN-001", "research_question": {"area": "cellular_senescence", "question": "How does a specified intervention change expression?"},
            "biological_context": {"species": "Mus musculus", "tissue": "liver"}, "design": {"primary_endpoint": "gene_expression_response"}}
    readiness = _ok(client.post("/api/v1/experiments/validate", headers=auth("alice"), json=spec))
    assert readiness["ready"] is False and "intervention_not_specified" in readiness["blockers"]
    sim = _ok(client.post("/api/v1/experiments/simulate", headers=auth("alice"), json=spec))
    assert sim["status"] == "blocked" and sim["predictions"] == []


def test_registry_and_templates_are_served(client):
    modules = _ok(client.get("/api/v1/system/modules", headers=auth("dave")))
    from collections import Counter

    from modules.registry import load_catalog

    catalog = load_catalog()
    expected = Counter(e.status.value for e in [*catalog.services, *catalog.domains])
    assert modules["counts"]["planned"] == expected["planned"] and any(b["status"] == "retired" for b in modules["baseline"])
    assert sum(modules["counts"].values()) >= 36  # every service and domain is listed, whatever its status
    templates = _ok(client.get("/api/v1/workflows/templates", headers=auth("alice")))["items"]
    assert len(templates) == 6 and templates[3]["loop"] is True
    assert _ok(client.get("/api/v1/benchmarks", headers=auth("alice")))["count"] >= 1
    selfcheck = _ok(client.post("/api/v1/workflows/runs", headers=auth("alice"), json={"workflow_id": "system.selfcheck"}), 202)
    assert selfcheck["state"] == "succeeded"
