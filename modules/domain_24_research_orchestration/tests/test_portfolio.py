"""Domain 24: the Research Portfolio decision board orders lanes by stated policy and items by each lane's own measure."""
from modules.domain_24_research_orchestration.portfolio import LANES, board
from tests.support import auth, register_synthetic, run_workflow

POLICY = {"lane_order": ["decisions", "integrity", "experiments", "evidence_gaps", "data"], "max_items_per_lane": 8, "next_count": 6}


def state(**kw):
    base = {"approvals": [], "experiments_to_conclude": [], "protocols_to_release": [], "integrity": None, "failed_runs": [], "ranking": None,
            "planned_candidates": [], "readiness": None, "missing_datasets": []}
    return base | kw


RANKING = {"result_id": "res_r", "candidates": [
    {"id": "qpcr-A", "title": "Measure A", "bits_per_100_cost": 0.17, "expected_bits": 0.55, "cost": 324, "power": 0.88, "prior": 0.35},
    {"id": "qpcr-B", "title": "Measure B", "bits_per_100_cost": 0.17, "expected_bits": 0.55, "cost": 324, "power": 0.88, "prior": 0.35},
    {"id": "qpcr-C", "title": "Measure C", "bits_per_100_cost": 0.05, "expected_bits": 0.2, "cost": 400, "power": 0.5, "prior": 0.35},
    {"id": "qpcr-D", "title": "Measure D", "bits_per_100_cost": 0.0, "expected_bits": 0.0, "cost": 400, "power": 0.05, "prior": 0.35},
]}


def test_empty_records_give_an_empty_board_without_inventing_items():
    out = board(state(), POLICY)
    assert out["headline"] is None and out["next"] == [] and [lane["id"] for lane in out["lanes"]] == list(LANES)
    assert all(not lane["items"] for lane in out["lanes"])


def test_people_waiting_come_first_by_policy_and_experiments_by_value():
    s = state(approvals=[{"id": "apr_1", "action": "lab.protocol.release", "subject_id": "exp_p", "requested_by": "alice", "reasons": ["pilot"], "age_days": 2.5}],
              ranking=RANKING, planned_candidates=["qpcr-B"])
    out = board(s, POLICY)
    assert out["headline"]["lane"] == "decisions" and out["headline"]["refs"] == ["apr_1"]
    exp = next(lane for lane in out["lanes"] if lane["id"] == "experiments")["items"]
    assert [i["id"] for i in exp] == ["exp-qpcr-A", "exp-qpcr-C"]  # B is already planned; D teaches nothing
    assert exp[0]["tied"] and not exp[1]["tied"] and exp[0]["unit"] == "bits per 100 cost units"
    reordered = board(s, POLICY | {"lane_order": ["experiments", "decisions"]})
    assert reordered["headline"]["lane"] == "experiments" and [lane["id"] for lane in reordered["lanes"]] == ["experiments", "decisions"]
    assert "not by a common score" in out["policy"]["statement"]


def test_integrity_gaps_and_data_lanes():
    s = state(integrity={"result_id": "res_a", "counts": {"dataset_version": {"verified": 3, "unreachable_or_unrecorded": 2}}, "changed": [{"kind": "passport", "id": "run_x"}]},
              failed_runs=[{"id": "run_f", "workflow_id": "aging.train_stage_classifier", "age_days": 1.0, "error": "missing column"}],
              readiness={"n_candidates": 3, "blockers": {"survives_falsification": 3}, "status_by_criterion": {"survives_falsification": {"contradicted": 3}},
                         "levers": [{"criterion": "survives_falsification", "title": "Survives falsification", "level": 2, "candidates_rising": 3}],
                         "candidates": [{"blocker": "survives_falsification", "next_step": "New cohort."}]},
              missing_datasets=[{"id": "gtex", "title": "GTEx", "tier": 2, "access": "open", "waiting_domains": ["02", "03", "14"]},
                                {"id": "ukb", "title": "UK Biobank", "tier": 3, "access": "controlled", "waiting_domains": ["14"]}])
    out = board(s, POLICY)
    lanes = {lane["id"]: lane["items"] for lane in out["lanes"]}
    assert [i["id"] for i in lanes["integrity"]] == ["changed-run_x", "unreachable", "failed-run_f"]
    assert lanes["evidence_gaps"][0]["metric"] == 3 and "contradicted for 3" in lanes["evidence_gaps"][0]["why"] and lanes["evidence_gaps"][0]["action"] == "New cohort."
    assert [i["id"] for i in lanes["data"]] == ["data-gtex", "data-ukb"]
    assert "--only gtex --register" in lanes["data"][0]["action"] and "never downloaded automatically" in lanes["data"][1]["action"]
    assert out["headline"]["id"] == "changed-run_x"


def test_api_and_workflow_on_synthetic_records(client, h5ad_path):
    empty = client.get("/api/v1/system/portfolio", headers=auth("alice")).json()
    assert empty["headline"]["lane"] == "data" and empty["counts"]["claims"] == 0  # only the dataset manifest is known
    assert all(p["number"] for p in empty["programmes"]) and len(empty["programmes"]) == 25
    version = register_synthetic(client, h5ad_path)
    run_workflow(client, "aging.gene_stability_audit", {"dataset_version_id": version}, {"max_features": 6})
    live = client.get("/api/v1/system/portfolio", headers=auth("alice")).json()
    gaps = next(lane for lane in live["lanes"] if lane["id"] == "evidence_gaps")["items"]
    assert gaps and gaps[0]["id"] == "gap-survives_falsification"  # the readiness ladder now has candidates
    assert client.get("/api/v1/system/portfolio/snapshot", headers=auth("alice")).json()["available"] is False
    run = run_workflow(client, "portfolio.review", {})
    snap = client.get("/api/v1/system/portfolio/snapshot", headers=auth("alice")).json()
    assert snap["available"] and snap["run_id"] == run["id"] and snap["policy"]["lane_order"][0] == "decisions"
