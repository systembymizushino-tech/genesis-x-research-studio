"""Domain 22: interlocks, layouts, export and dry run, approval-gated release, campaigns and the optimiser.

Everything here is software behaviour on synthetic designs and analytic functions, not laboratory data.
"""
import numpy as np
import pytest

from genesis_x_core.errors import ReadinessError
from modules.domain_22_lab_automation.export import dry_run, to_opentrons
from modules.domain_22_lab_automation.layout import is_edge
from modules.domain_22_lab_automation.optimizer import FUNCTIONS, benchmark, branin, hartmann3
from modules.domain_22_lab_automation.protocol import PlateProtocol, check_protocol
from modules.domain_22_lab_automation.qpcr import build_qpcr_protocol
from tests.support import auth, run_workflow

GROUPS = {"young": 6, "old": 6}


def plate(fmt="96", edges=False, seed=42, **kw):
    return build_qpcr_protocol(protocol_id="test", title="qPCR test plate", target_gene="Gene1", groups=GROUPS, plate_format=fmt,
                               avoid_edges=edges, seed=seed, **kw)


def failed(protocol: PlateProtocol) -> set[str]:
    return {c["id"] for c in check_protocol(protocol)["checks"] if not c["passed"]}


def mutate(protocol: PlateProtocol, fn) -> PlateProtocol:
    data = protocol.model_dump(mode="json")
    fn(data)
    return PlateProtocol.model_validate(data)


def test_a_qpcr_plate_passes_every_interlock_in_both_formats():
    for fmt, edges in (("96", False), ("384", True), ("384", False)):
        protocol, layout = plate(fmt, edges)
        report = check_protocol(protocol)
        assert report["passed"], [c for c in report["checks"] if not c["passed"]]
        assert layout["used_wells"] == 6 * 2 * 2 * 3 + 2 * 3 * 3  # samples x assays x replicates + assays x controls x replicates
        assert {w.assay for w in protocol.wells} == {"Gene1", "Actb"}
        if edges:
            assert not any(is_edge(w.well, fmt) for w in protocol.wells)
    with pytest.raises(ReadinessError) as err:  # 90 reactions cannot fit the 60 inner wells of a 96-well plate
        plate("96", True)
    assert "384" in str(err.value) and err.value.details["usable_wells"] == 60


def test_layouts_are_seeded_random_permutations():
    a, b, c = plate(seed=1)[0], plate(seed=1)[0], plate(seed=2)[0]
    assert [w.model_dump() for w in a.wells] == [w.model_dump() for w in b.wells]
    assert [w.model_dump() for w in a.wells] != [w.model_dump() for w in c.wells]
    balance = plate(seed=1)[1]["balance"]
    assert {g["group"] for g in balance} == {"young", "old"} and all(g["wells"] == 36 for g in balance)


@pytest.mark.parametrize("name, change, expected", [
    ("missing no-template control", lambda d: (d.__setitem__("wells", [w for w in d["wells"] if w["role"] != "ntc"]),
                                                d["blocks"][-1].__setitem__("transfers", [t for t in d["blocks"][-1]["transfers"]
                                                                                         if t["source"]["well"] != "B1" or t["source"]["labware"] != "reagents"])),
     {"controls"}),
    ("transfer above the pipette's range", lambda d: d["blocks"][0].__setitem__("volume_ul", 25.0), {"pipette_volumes"}),
    ("too few tips", lambda d: next(p for p in d["pipettes"]).__setitem__("tip_racks", d["pipettes"][0]["tip_racks"][:1])
     or d["blocks"].append({**d["blocks"][-1], "label": "again"}), {"tips"}),
    ("temperature below the module's range", lambda d: d["temperature"].__setitem__("target_c", 2.0), {"temperature"}),
    ("two items in one slot", lambda d: d["labware"][2].__setitem__("slot", 1), {"deck"}),
    ("source loaded into its dead volume", lambda d: d["reagents"][0].__setitem__("load_ul", 100.0), {"volumes"}),
    ("a reused tip touching liquid", lambda d: d["blocks"][-1].__setitem__("tip", "one_per_block"), {"tips"}),
    ("a well with no template", lambda d: d["blocks"][-1]["transfers"].pop(), {"plate_map"}),
    ("an overfilled well", lambda d: d["blocks"].append({**d["blocks"][0], "label": "extra mix", "transfers": d["blocks"][0]["transfers"][:1]}),
     {"plate_map"}),
])
def test_interlocks_block_unsafe_or_incomplete_protocols(name, change, expected):
    protocol = mutate(plate()[0], change)
    got = failed(protocol)
    assert expected <= got, (name, got)
    assert check_protocol(protocol)["status"] == "blocked"


def test_an_overfilled_well_and_a_missing_reference_gene_are_caught():
    protocol = mutate(plate()[0], lambda d: d["blocks"][0].__setitem__("volume_ul", 19.0))
    assert "plate_map" in failed(protocol)  # wells end at 24 µL instead of the 20 µL reaction
    small = mutate(plate()[0], lambda d: d.__setitem__("labware", [lw if lw["name"] != "plate" else lw | {"load_name": "appliedbiosystemsmicroamp_384_wellplate_40ul"}
                                                                   for lw in d["labware"]]))
    assert check_protocol(small)["passed"]  # same wells exist on a 384 plate and 20 µL fits 40 µL
    no_ref = mutate(plate()[0], lambda d: (d.__setitem__("wells", [w for w in d["wells"] if not (w["assay"] == "Actb" and w["sample_id"] == "old-1")])))
    assert {"reference_gene", "plate_map"} <= failed(no_ref)


def test_the_exported_script_fills_the_plate_exactly_as_planned():
    for fmt, edges in (("96", False), ("384", True)):
        protocol = plate(fmt, edges)[0]
        script = to_opentrons(protocol)
        assert "DRAFT: NOT RELEASED" in script and protocol.fingerprint() in script and "apiLevel" in script
        result = dry_run(protocol, script=script)
        assert result["ok"] and result["matches_plan"], result["error"] or result["mismatches"][:3]
        n = len(protocol.wells)
        assert result["tips_used"] == {"p20": n + 2}
        assert result["command_counts"]["dispense"] == 2 * n and result["command_counts"]["mix"] == n
        assert set(result["plate_volumes"].values()) == {protocol.requirements.reaction_ul}


def test_the_simulated_robot_refuses_impossible_or_tampered_scripts():
    protocol = plate()[0]
    script = to_opentrons(protocol)
    tampered = script.replace("p20.dispense(5.0", "p20.dispense(4.0", 1)
    assert dry_run(protocol, script=tampered)["error"]["message"].startswith("p20 drops a tip still holding")
    assert "only opentrons is allowed" in dry_run(protocol, script="import os\n" + script)["error"]["message"]
    over = script.replace("p20.aspirate(15.0", "p20.aspirate(21.0", 1)
    assert "outside p20_single_gen2" in dry_run(protocol, script=over)["error"]["message"]
    reuse = mutate(protocol, lambda d: d["blocks"][-1].__setitem__("tip", "one_per_block"))
    assert not dry_run(reuse)["ok"]  # one tip for every template carries liquid between samples
    cold = script.replace("temperature.set_temperature(4)", "temperature.set_temperature(2)")
    assert "outside the module" in dry_run(protocol, script=cold)["error"]["message"]


def _planned_experiment(client, gene="Gene1", n=4):
    design = {"kind": "qpcr_age_comparison", "gene": gene, "animals_per_group": n, "claim": f"{gene} differs with age.",
              "design": f"{n} young and {n} old mice, liver, 3 technical replicates"}
    r = client.post("/api/v1/experiments", json={"title": f"Measure {gene} by qPCR", "design": design}, headers=auth("alice"))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_release_needs_a_different_persons_approval_and_an_unchanged_protocol(client):
    exp_id = _planned_experiment(client)
    r = client.post("/api/v1/lab/protocols", json={"experiment_id": exp_id, "plate_format": "96"}, headers=auth("alice"))
    assert r.status_code == 201, r.text
    proto = r.json()
    assert proto["status"] == "draft" and proto["checks"]["passed"] and len(proto["protocol"]["wells"]) == 4 * 2 * 2 * 3 + 18
    pid = proto["id"]
    sim = client.post(f"/api/v1/lab/protocols/{pid}/dry-run", headers=auth("alice")).json()
    assert sim["ok"] and len(sim["first_steps"]) == 60
    viewed = client.get(f"/api/v1/lab/protocols/{pid}/simulate", params={"steps": 5}, headers=auth("bob")).json()
    assert viewed["ok"] and len(viewed["first_steps"]) == 5 and viewed["path"] == sim["path"]
    assert len(client.get(f"/api/v1/lab/protocols/{pid}", headers=auth("bob")).json()["dry_runs"]) == 1  # viewing records nothing
    draft = client.get(f"/api/v1/lab/protocols/{pid}/script", headers=auth("bob")).json()
    assert not draft["released"] and "DRAFT-NOT-RELEASED" in draft["filename"] and "DRAFT: NOT RELEASED" in draft["text"]
    assert client.get(f"/api/v1/lab/protocols/{pid}/worklist", headers=auth("bob")).json()["count"] == len(proto["protocol"]["wells"]) * 2

    assert client.post(f"/api/v1/lab/protocols/{pid}/release", headers=auth("alice")).status_code == 409  # nothing requested yet
    assert client.post(f"/api/v1/lab/protocols/{pid}/request-release", json={"reason": "short"}, headers=auth("alice")).status_code == 422
    assert client.post(f"/api/v1/lab/protocols/{pid}/request-release", json={"reason": "Pilot plate for Gene1"}, headers=auth("dave")).status_code == 403
    r = client.post(f"/api/v1/lab/protocols/{pid}/request-release", json={"reason": "Pilot plate for Gene1 before the full cohort"}, headers=auth("alice"))
    assert r.status_code == 200 and r.json()["status"] == "awaiting_release"
    approval_id = r.json()["approval"]["id"]
    assert client.post(f"/api/v1/lab/protocols/{pid}/release", headers=auth("alice")).json()["error"]["code"] == "approval_required"
    decide = {"approve": True, "rationale": "Controls, volumes and layout checked against the plan."}
    assert client.post(f"/api/v1/governance/approvals/{approval_id}/decide", json=decide, headers=auth("alice")).status_code == 403  # own request
    assert client.post(f"/api/v1/governance/approvals/{approval_id}/decide", json=decide, headers=auth("dave")).status_code == 403  # an agent
    assert client.post(f"/api/v1/governance/approvals/{approval_id}/decide", json=decide, headers=auth("bob")).status_code == 200
    released = client.post(f"/api/v1/lab/protocols/{pid}/release", headers=auth("alice")).json()
    assert released["status"] == "released" and released["release"]["approver"] == "bob"
    final = client.get(f"/api/v1/lab/protocols/{pid}/script", headers=auth("alice")).json()
    assert final["released"] and f"approval {approval_id}" in final["text"] and "DRAFT" not in final["filename"]

    # A rejected request leaves the protocol rejected, never released.
    other = client.post("/api/v1/lab/protocols", json={"experiment_id": exp_id, "plate_format": "384", "avoid_edges": True}, headers=auth("alice")).json()
    a2 = client.post(f"/api/v1/lab/protocols/{other['id']}/request-release", json={"reason": "Same plate on 384 wells"}, headers=auth("alice")).json()["approval"]["id"]
    client.post(f"/api/v1/governance/approvals/{a2}/decide", json={"approve": False, "rationale": "Use the 96-well plate already approved."}, headers=auth("bob"))
    assert client.get(f"/api/v1/lab/protocols/{other['id']}", headers=auth("alice")).json()["status"] == "rejected"
    assert client.post(f"/api/v1/lab/protocols/{other['id']}/release", headers=auth("alice")).status_code == 409
    listed = client.get("/api/v1/lab/protocols", headers=auth("alice")).json()
    assert {i["status"] for i in listed["items"]} == {"released", "rejected"}
    assert client.get("/api/v1/lab/status", headers=auth("alice")).json()["protocols_by_status"] == {"released": 1, "rejected": 1}


def test_a_plate_for_a_concluded_or_non_qpcr_experiment_is_refused(client):
    r = client.post("/api/v1/experiments", json={"title": "Not qPCR", "design": {"kind": "independent_cohort_scrnaseq"}}, headers=auth("alice"))
    assert client.post("/api/v1/lab/protocols", json={"experiment_id": r.json()["id"]}, headers=auth("alice")).status_code == 422
    assert client.post("/api/v1/lab/protocols", json={"experiment_id": "exp_missing"}, headers=auth("alice")).status_code == 404
    assert client.get("/api/v1/lab/plates/preview", headers=auth("alice")).status_code == 404  # no Domain 08 ranking yet


def test_a_campaign_suggests_then_learns_from_recorded_measurements(client):
    body = {"title": "Synthetic test campaign", "objective": {"measurement": "branin value", "direction": "minimize"},
            "parameters": [{"name": "x1", "low": -5, "high": 10}, {"name": "x2", "low": 0, "high": 15}], "budget": 7, "initial_points": 4, "seed": 3}
    c = client.post("/api/v1/lab/campaigns", json=body, headers=auth("alice")).json()
    cid = c["id"]
    start = client.post(f"/api/v1/lab/campaigns/{cid}/suggest", json={"n": 4}, headers=auth("alice")).json()["suggestions"]
    assert [s["method"] for s in start] == ["latin_hypercube"] * 4
    assert all(-5 <= s["params"]["x1"] <= 10 and 0 <= s["params"]["x2"] <= 15 for s in start)
    items = [{"suggestion_index": s["index"], "value": branin(np.array([s["params"]["x1"], s["params"]["x2"]]))} for s in start]
    view = client.post(f"/api/v1/lab/campaigns/{cid}/observations", json={"items": items}, headers=auth("alice")).json()["campaign"]
    assert view["budget_used"] == 4 and view["best"]["value"] == min(i["value"] for i in items)
    assert view["model"] and len(view["model"]["slices_through_best"]) == 2
    nxt = client.post(f"/api/v1/lab/campaigns/{cid}/suggest", json={}, headers=auth("alice")).json()["suggestions"][0]
    assert nxt["method"] == "gp_ei" and nxt["based_on_measurements"] == 4 and nxt["expected_improvement"] >= 0
    assert client.post(f"/api/v1/lab/campaigns/{cid}/suggest", json={"n": 2}, headers=auth("alice")).status_code == 422  # one at a time after the start
    bad = client.post(f"/api/v1/lab/campaigns/{cid}/observations", json={"items": [{"params": {"x1": 50, "x2": 1}, "value": 1.0}]}, headers=auth("alice"))
    assert bad.status_code == 422
    for _ in range(2):
        client.post(f"/api/v1/lab/campaigns/{cid}/suggest", json={}, headers=auth("alice"))
    assert client.post(f"/api/v1/lab/campaigns/{cid}/suggest", json={}, headers=auth("alice")).status_code == 409  # budget of 7 spent
    closed = client.post(f"/api/v1/lab/campaigns/{cid}/close", json={"reason": "test complete"}, headers=auth("alice")).json()
    assert closed["status"] == "concluded"
    assert client.post("/api/v1/lab/campaigns", json=body | {"initial_points": 9}, headers=auth("alice")).status_code == 422


def test_the_optimiser_beats_random_search_on_known_functions():
    assert branin(np.array([np.pi, 2.275])) == pytest.approx(FUNCTIONS["branin"]["minimum"], abs=1e-5)
    assert hartmann3(np.array([0.114614, 0.555649, 0.852547])) == pytest.approx(FUNCTIONS["hartmann3"]["minimum"], abs=1e-4)
    result = benchmark(["branin"], budget=16, initial=5, repeats=4, seed=11, candidates=500)["results"][0]
    assert result["methods"]["gp_ei"]["final_regret_median"] < result["methods"]["random"]["final_regret_median"]
    assert all(np.diff(result["methods"]["gp_ei"]["median_curve"]) <= 1e-12)  # best-so-far never gets worse


def test_benchmark_workflow_and_sandbox(client):
    run = run_workflow(client, "lab.optimizer_benchmark", {}, {"functions": "branin", "budget": 10, "initial_points": 4, "repeats": 2, "candidates": 300})
    report = client.get("/api/v1/lab/benchmark", headers=auth("alice")).json()
    assert report["available"] and report["run_id"] == run["id"] and report["label"].startswith("Software test")
    surface = client.get("/api/v1/lab/sandbox/surface", params={"function": "branin", "resolution": 9}, headers=auth("alice")).json()
    assert len(surface["z"]) == 9 and len(surface["z"][0]) == 9
    trace = client.get("/api/v1/lab/sandbox/run", params={"budget": 8, "initial_points": 4}, headers=auth("alice")).json()
    assert len(trace["y"]) == 8 and trace["regret"][-1] <= trace["regret"][0] and "Synthetic" in trace["note"]
