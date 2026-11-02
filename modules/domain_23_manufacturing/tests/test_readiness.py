"""Domain 23: the readiness ladder scores only what the records show, gates levels, and never scores a missing source."""
import copy

from modules.domain_23_manufacturing.readiness import LADDER, assess, assess_candidate, level_if
from tests.support import auth, register_synthetic, run_workflow

FALSIFIED = {"result_id": "res_f", "replication": "not_run", "tests": [
    {"id": "label_permutation_stability", "verdict": "falsified", "p_value": 0.53},
    {"id": "matched_random_gene_sets", "verdict": "falsified", "p_value": 0.16},
    {"id": "sex_confounding", "verdict": "survived", "p_value": None},
]}
SURVIVED = {"result_id": "res_s", "replication": "not_run", "tests": [{"id": t, "verdict": "survived", "p_value": 0.01} for t in
                                                                       ("label_permutation_stability", "matched_random_gene_sets", "sex_confounding")]}
STRONG = {"nominated_by": ["test"], "selected_folds": 9, "mean_rank": 3.0, "human_orthologs": ["GENE1"], "aging_annotations": ["GenAge"], "diseases": ["obesity"],
          "graph_available": True, "compounds": ["Aspirin"], "experiments": [], "protocols": [], "claims": []}


def status(result, cid):
    return next(c["status"] for c in result["criteria"] if c["id"] == cid)


def test_the_ladder_has_ten_rungs_and_two_have_no_source():
    assert [r.level for r in LADDER] == list(range(10))
    r = assess_candidate("Gene1", copy.deepcopy(STRONG), {"n_folds": 9, "stability_run_id": "run_1", "falsification": SURVIVED})
    assert status(r, "tractability") == "no_source" and status(r, "safety_developability") == "no_source"
    assert len(r["criteria"]) == 10 and all(c["evidence"] is not None for c in r["criteria"])


def test_a_falsified_gene_list_blocks_every_candidate_at_level_1():
    r = assess_candidate("Gene1", copy.deepcopy(STRONG), {"n_folds": 9, "stability_run_id": "run_1", "falsification": FALSIFIED})
    assert r["level"] == 1 and r["blocker"] == "survives_falsification" and r["blocker_status"] == "contradicted"
    assert "survives_falsification" in r["contradicted"]
    assert status(r, "biological_plausibility") == "met" and status(r, "chemical_matter") == "met"  # still reported above the blocker
    assert {"biological_plausibility", "chemical_matter"} <= set(r["met_above_level"])
    assert any("p = 0.53" in e["detail"] for c in r["criteria"] for e in c["evidence"] if e.get("detail"))


def test_levels_climb_only_as_far_as_the_evidence_goes():
    shared = {"n_folds": 9, "stability_run_id": "run_1", "falsification": SURVIVED, "power_threshold": 0.8}
    facts = copy.deepcopy(STRONG)
    assert assess_candidate("Gene1", facts, shared)["level"] == 3  # no experiment planned yet
    facts["experiments"] = [{"id": "exp_1", "status": "planned", "power": 0.88, "outcome": None}]
    r = assess_candidate("Gene1", facts, shared)
    assert r["level"] == 3 and "plate" in r["next_step"]  # planned, but no released protocol
    facts["protocols"] = [{"id": "exp_p", "status": "released"}]
    assert assess_candidate("Gene1", facts, shared)["level"] == 4
    facts["experiments"] = [{"id": "exp_1", "status": "concluded", "power": 0.88, "outcome": "positive", "p_value": 0.01, "direction_matches": True}]
    assert assess_candidate("Gene1", facts, shared)["level"] == 5
    facts["claims"] = [{"id": "clm_1", "maturity": "E2"}]
    r = assess_candidate("Gene1", facts, shared)
    assert r["level"] == 6 and r["blocker"] == "tractability" and r["blocker_status"] == "no_source"  # stops where a source is missing
    facts["experiments"][0] |= {"outcome": "negative", "direction_matches": None}
    assert status(assess_candidate("Gene1", facts, shared), "experimental_support") == "contradicted"


def test_partial_selection_missing_ortholog_and_absent_graph():
    shared = {"n_folds": 9, "stability_run_id": "run_1", "falsification": None}
    r = assess_candidate("Gene2", {"nominated_by": ["x"], "selected_folds": 6, "human_orthologs": [], "graph_available": False}, shared)
    assert r["level"] == 0 and r["blocker"] == "reproducible_signal" and "6 of 9" in r["criteria"][1]["summary"]
    assert status(r, "survives_falsification") == "not_met" and status(r, "biological_plausibility") == "not_met"
    assert status(r, "chemical_matter") == "no_source"


def test_portfolio_summary_and_levers():
    shared = {"n_folds": 9, "stability_run_id": "run_1", "falsification": FALSIFIED}
    cands = {"A": copy.deepcopy(STRONG), "B": copy.deepcopy(STRONG) | {"aging_annotations": [], "diseases": []}, "C": copy.deepcopy(STRONG) | {"selected_folds": 5}}
    rep = assess(cands, shared)
    assert rep["n_candidates"] == 3 and rep["levels"]["1"] == 2 and rep["levels"]["0"] == 1
    assert rep["highest_leverage"]["criterion"] == "survives_falsification" and rep["highest_leverage"]["candidates_blocked"] == 2
    lever = next(lv for lv in rep["levers"] if lv["criterion"] == "survives_falsification")
    assert lever["candidates_rising"] == 2 and lever["levels_after"]["3"] == 1 and lever["levels_after"]["2"] == 1  # A climbs to 3, B to 2
    a = next(r for r in rep["candidates"] if r["symbol"] == "A")
    assert level_if(a["criteria"], {"survives_falsification", "tractability"}) == 3  # a no-source rung cannot be lifted by assumption
    assert rep["status_by_criterion"]["survives_falsification"] == {"contradicted": 3}


def test_workflow_and_api_on_synthetic_data(client, h5ad_path):
    assert client.get("/api/v1/manufacturing/readiness/live", headers=auth("alice")).json()["available"] is False
    version = register_synthetic(client, h5ad_path)
    run_workflow(client, "aging.gene_stability_audit", {"dataset_version_id": version}, {"max_features": 6})
    live = client.get("/api/v1/manufacturing/readiness/live", headers=auth("alice")).json()
    assert live["available"] and live["n_candidates"] >= 1 and live["snapshot"] is None
    first = live["candidates"][0]
    assert first["level"] == 1 and first["blocker"] == "survives_falsification" and first["blocker_status"] == "not_met"  # no battery run
    assert {s["what"] for s in live["sources"]} == {"aging.gene_stability_audit"}
    assert client.get("/api/v1/manufacturing/readiness", headers=auth("alice")).json()["available"] is False
    run = run_workflow(client, "readiness.assess", {})
    stored = client.get("/api/v1/manufacturing/readiness", headers=auth("alice")).json()
    assert stored["available"] and stored["run_id"] == run["id"] and stored["n_candidates"] == live["n_candidates"]
    again = client.get("/api/v1/manufacturing/readiness/live", headers=auth("alice")).json()
    assert again["snapshot"]["run_id"] == run["id"] and again["snapshot"]["changed"] == []
    one = client.get(f"/api/v1/manufacturing/readiness/candidates/{first['symbol']}", headers=auth("alice")).json()
    assert one["symbol"] == first["symbol"] and len(one["ladder"]) == 10
    assert client.get("/api/v1/manufacturing/readiness/candidates/NOPE", headers=auth("alice")).status_code == 404
    assert len(client.get("/api/v1/manufacturing/readiness/ladder", headers=auth("alice")).json()["items"]) == 10
