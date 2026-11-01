"""Domain 18: every declared benchmark is well formed, has a baseline, and names workflows that exist."""
import pytest
from pydantic import ValidationError

from genesis_x_workflows.definitions import list_workflows
from modules.domain_18_model_reliability.benchmarks import load_benchmarks
from tests.support import auth
from workflows import load_all


def test_benchmarks_name_registered_workflows():
    load_all()
    registered = {w.id for w in list_workflows()}
    benchmarks = load_benchmarks()
    assert {b["id"] for b in benchmarks} >= {"bench.age_x.tms_liver_stage", "bench.causal.age_x_falsification", "bench.quantum.molecular_ground_states"}
    for b in benchmarks:
        assert b["baselines"], b["id"]
        assert all(p["workflow"] in registered for p in b["protocols"]), b["id"]


def test_a_benchmark_without_a_baseline_is_rejected(tmp_path):
    (tmp_path / "bad.yaml").write_text("id: bench.bad\ntitle: t\nstatus: defined\ndomain: B\nunit_of_analysis: donor\n"
                                       "protocols: [{workflow: aging.train_stage_classifier, description: d}]\nbaselines: []\nmetrics: [accuracy]\nlimitations: [x]\n")
    with pytest.raises(ValidationError):
        load_benchmarks(tmp_path)


def test_benchmarks_are_served(client):
    body = client.get("/api/v1/benchmarks", headers=auth("alice")).json()
    assert body["count"] == len(load_benchmarks()) and all("file" in b for b in body["items"])
