"""Domain 19: the reproducibility audit finds files that changed after they were recorded, and says so without repairing them."""
from tests.support import auth, register_synthetic, run_workflow


def test_audit_reports_intact_then_detects_tampering(client, roots, h5ad_path):
    h = auth("alice")
    assert client.get("/api/v1/reports/integrity", headers=h).json()["available"] is False
    version = register_synthetic(client, h5ad_path)
    qc = run_workflow(client, "data.dataset_qc", {"dataset_version_id": version})
    run_workflow(client, "integrity.reproducibility_audit", {})
    first = client.get("/api/v1/reports/integrity", headers=h).json()
    assert first["verdict"] == "intact" and first["audit_chain"]["valid"]
    kinds = {(i["kind"], i["status"]) for i in first["items"]}
    assert ("dataset_version", "verified") in kinds

    # Change a recorded output and the dataset file after the fact.
    report = roots["results"] / qc["id"] / "qc-report.json"
    report.write_text(report.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with h5ad_path.open("ab") as handle:
        handle.write(b"\0")
    run_workflow(client, "integrity.reproducibility_audit", {})
    second = client.get("/api/v1/reports/integrity", headers=h).json()
    assert second["verdict"] == "integrity_problem"
    changed = {(c["kind"], c["id"]) for c in second["changed"]}
    assert ("dataset_version", version) in changed and ("passport", qc["id"]) in changed
    assert report.read_text(encoding="utf-8").endswith(" ")  # reported, never repaired
