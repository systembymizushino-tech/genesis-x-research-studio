"""Research Portfolio Intelligence Engine: where the next unit of effort should go, and why.

The engine reads what the platform holds and lays it out as a decision board in lanes:

``decisions``      things only a person can move (approvals, experiments with measurements to conclude,
                   protocols waiting for review);
``integrity``      recorded results that no longer verify, and failed runs never rerun;
``experiments``    the Experiment Value ranking (expected information per unit cost, Domain 08);
``evidence_gaps``  readiness criteria that block the most candidates (Domain 23);
``data``           unregistered datasets, weighted by how many domains they serve.

Each lane orders its items by its own measure, in that measure's units. Lanes are not put on a common
scale: the order between lanes is a stated, editable policy (``config.yaml``), not an optimisation. No
probability is invented; every item cites its records.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

LANES = {
    "decisions": "Waiting on a person",
    "integrity": "Integrity",
    "experiments": "Experiments worth running",
    "evidence_gaps": "Evidence gaps",
    "data": "Data that would unblock the most",
}


def _item(lane: str, iid: str, title: str, metric: float | int | None, unit: str, why: str, action: str, href: str | None = None,
          refs: list[str] | None = None, tie: bool = False) -> dict[str, Any]:
    return {"lane": lane, "id": iid, "title": title, "metric": metric, "unit": unit, "why": why, "action": action, "href": href,
            "refs": refs or [], "tied": tie}


def board(state: dict[str, Any], policy: dict[str, Any]) -> dict[str, Any]:
    """Build the lanes from gathered state and order them by policy. Pure: no database access."""
    lanes: dict[str, list[dict[str, Any]]] = {k: [] for k in LANES}

    for a in state.get("approvals", []):
        lanes["decisions"].append(_item("decisions", f"approval-{a['id']}", f"Decide: {a['action'].replace('.', ' ')} for {a['subject_id']}", a["age_days"], "days waiting",
                                        f"Requested by {a['requested_by']}: {'; '.join(a['reasons'][:1])}", "A reviewer other than the requester decides on the Governance page.",
                                        "/governance", [a["id"]]))
    for e in state.get("experiments_to_conclude", []):
        lanes["decisions"].append(_item("decisions", f"conclude-{e['id']}", f"Conclude: {e['title']}", e["observations"], "measurements recorded",
                                        "Measurements are in; the pre-registered test has not been run.", "Conclude it on the Experiment value page.",
                                        f"/experiments?experiment={e['id']}#experiment", [e["id"]]))
    for p in state.get("protocols_to_release", []):
        lanes["decisions"].append(_item("decisions", f"release-{p['id']}", f"Release: {p['title']}", None, "", "Approved; the requester has not released it.",
                                        "Release it on the Lab page.", f"/lab?protocol={p['id']}#release", [p["id"]]))
    lanes["decisions"].sort(key=lambda x: -(x["metric"] or 0))

    audit = state.get("integrity")
    if audit:
        for c in audit.get("changed", [])[:20]:
            lanes["integrity"].append(_item("integrity", f"changed-{c.get('id', c.get('uri', ''))}", f"Changed since recorded: {c.get('kind', 'record')} {c.get('id', '')}", None, "",
                                            "Its file no longer matches the checksum recorded with it.", "Find out why before anything builds on it; rerun the producing workflow.",
                                            "/governance", [audit["result_id"]]))
        unreachable = sum(v.get("unreachable_or_unrecorded", 0) for v in (audit.get("counts") or {}).values() if isinstance(v, dict))
        if unreachable:
            lanes["integrity"].append(_item("integrity", "unreachable", f"{unreachable} recorded file(s) not reachable on this host", unreachable, "files",
                                            "The audit could not open them here; they may live on another machine.", "Run integrity.reproducibility_audit where the data lives.",
                                            "/governance", [audit["result_id"]]))
    for r in state.get("failed_runs", []):
        lanes["integrity"].append(_item("integrity", f"failed-{r['id']}", f"Failed run never rerun: {r['workflow_id']}", r["age_days"], "days ago",
                                        (r.get("error") or "")[:160], "Read the error, fix the input and rerun it from the Workflows page.", f"/workflows#{r['id']}", [r["id"]]))

    ranking = state.get("ranking")
    if ranking:
        top = [c for c in ranking["candidates"] if c["bits_per_100_cost"] > 0]
        best = top[0]["bits_per_100_cost"] if top else None
        planned = set(state.get("planned_candidates", []))
        for c in top[: int(policy.get("max_items_per_lane", 8))]:
            if c["id"] in planned:
                continue
            lanes["experiments"].append(_item(
                "experiments", f"exp-{c['id']}", c["title"], round(c["bits_per_100_cost"], 4), "bits per 100 cost units",
                f"{c['expected_bits']:.3f} bits expected for {c['cost']:.0f} units; power {c['power']:.0%}; belief {c['prior']:.0%} now.",
                "Plan it on the Experiment value page, then store and release its plate on the Lab page.", f"/experiments#cand-{c['id']}",
                [ranking["result_id"]], tie=best is not None and abs(c["bits_per_100_cost"] - best) < 1e-9))

    readiness = state.get("readiness")
    if readiness:
        for lever in readiness.get("levers", [])[: int(policy.get("max_items_per_lane", 8))]:
            blocked = readiness["blockers"].get(lever["criterion"], 0)
            status = readiness["status_by_criterion"].get(lever["criterion"], {})
            lanes["evidence_gaps"].append(_item(
                "evidence_gaps", f"gap-{lever['criterion']}", f"{lever['title']} (rung {lever['level']})", lever["candidates_rising"], "candidates would rise",
                f"Blocks {blocked} of {readiness['n_candidates']} candidates at this rung" + (f"; contradicted for {status['contradicted']}" if status.get("contradicted") else "") + ".",
                next((c["next_step"] for c in readiness["candidates"] if c["blocker"] == lever["criterion"] and c["next_step"]), "See the Readiness page."),
                "/readiness", []))

    by_dataset = state.get("missing_datasets", [])
    for d in sorted(by_dataset, key=lambda x: (-len(x["waiting_domains"]), x["tier"], x["id"]))[: int(policy.get("max_items_per_lane", 8))]:
        lanes["data"].append(_item(
            "data", f"data-{d['id']}", d["title"], len(d["waiting_domains"]), "domains served",
            f"Tier {d['tier']}, {d['access']}; serves {', '.join(d['waiting_domains'])}.",
            "genesis-x data fetch --only " + d["id"] + " --register" if d["access"] == "open" else f"Request access ({d['access']}); it is never downloaded automatically.",
            "/datasets", [d["id"]]))

    order = [lane for lane in policy.get("lane_order", list(LANES)) if lane in LANES]
    ordered = [item for lane in order for item in lanes[lane]]
    headline = ordered[0] if ordered else None
    return {
        "lanes": [{"id": k, "title": LANES[k], "items": lanes[k], "measure": next((i["unit"] for i in lanes[k] if i["unit"]), "")} for k in order],
        "next": ordered[: int(policy.get("next_count", 6))],
        "headline": headline,
        "policy": {"lane_order": order, "statement": "Lanes are ordered by this stated policy, not by a common score: each lane's measure is in its own units. "
                                                       "People's pending decisions come first because they are cheap and unblock work."},
    }


def programmes(manifests: list[dict[str, Any]], runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each domain as a programme: what is built, what is missing, and its latest run."""
    latest: dict[str, dict[str, Any]] = {}
    count: dict[str, int] = defaultdict(int)
    for r in runs:
        count[r["module"]] += 1
        if r["module"] not in latest or r["created_at"] > latest[r["module"]]["created_at"]:
            latest[r["module"]] = r
    out = []
    for m in manifests:
        workflows = m["workflows"]
        mine = [r for r in runs if r["workflow_id"] in workflows]
        last = max(mine, key=lambda r: r["created_at"]) if mine else None
        out.append({"number": m["number"], "id": m["id"], "name": m["name"], "status": m["status"], "validation": m["validation_status"],
                    "dashboard": m["dashboard"], "implemented": len(m["implemented"]), "gaps": len(m["gaps"]), "workflows": len(workflows),
                    "runs": len(mine), "last_run": None if last is None else {"id": last["id"], "workflow_id": last["workflow_id"], "state": last["state"], "created_at": last["created_at"]},
                    "missing": [d["name"] for d in m["dependencies"] if d["status"] in ("missing", "not_configured", "unavailable")]})
    return out


# --- Reading the platform's records -----------------------------------------------------------------

def gather(session) -> dict[str, Any]:
    from datetime import datetime, timezone

    import yaml
    from sqlalchemy import func, select

    from genesis_x_core.storage.orm import Approval, Claim, Dataset, EvidenceLink, Experiment, Observation, WorkflowRun
    from modules.domain_08_experimental_science import service as experiments
    from modules.domain_19_scientific_integrity.audit import latest_audit
    from modules.domain_23_manufacturing.readiness import assess, gather as gather_readiness
    from modules.registry import MODULES_DIR, load_catalog, load_manifests

    now = datetime.now(timezone.utc)

    def age(ts) -> float:
        ts = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        return round((now - ts).total_seconds() / 86400, 1)

    state: dict[str, Any] = {}
    state["approvals"] = [{"id": a.id, "action": a.action, "subject_id": a.subject_id, "requested_by": a.requested_by, "reasons": a.reasons or [], "age_days": age(a.created_at)}
                          for a in session.execute(select(Approval).where(Approval.decision == "pending")).scalars()]
    running = session.execute(select(Experiment).where(Experiment.kind == "experiment", Experiment.status == "running")).scalars().all()
    state["experiments_to_conclude"] = [{"id": e.id, "title": e.title, "observations": session.scalar(select(func.count()).select_from(Observation).where(Observation.experiment_id == e.id)) or 0}
                                        for e in running]
    to_release = []
    for p in session.execute(select(Experiment).where(Experiment.kind == "plate_protocol", Experiment.status == "awaiting_release")).scalars():
        a = session.get(Approval, p.approval_id) if p.approval_id else None
        if a is not None and str(a.decision) == "approved":
            to_release.append({"id": p.id, "title": p.title})
    state["protocols_to_release"] = to_release

    audit = latest_audit(session)
    state["integrity"] = None if audit is None else {"result_id": audit["result_id"], "verdict": audit.get("verdict"), "counts": audit.get("counts"), "changed": audit.get("changed") or []}

    all_runs = list(session.execute(select(WorkflowRun).order_by(WorkflowRun.created_at.desc()).limit(500)).scalars())
    succeeded_since: dict[str, Any] = {}
    for r in all_runs:
        if r.state == "succeeded":
            succeeded_since[r.workflow_id] = max(succeeded_since.get(r.workflow_id, r.created_at), r.created_at)
    state["failed_runs"] = [{"id": r.id, "workflow_id": r.workflow_id, "age_days": age(r.created_at), "error": ((r.error or {}).get("message") if isinstance(r.error, dict) else str(r.error or ""))}
                            for r in all_runs if r.state == "failed" and not (r.workflow_id in succeeded_since and succeeded_since[r.workflow_id] > r.created_at)][:10]

    state["ranking"] = experiments.ranking(session, None)
    state["planned_candidates"] = [(e.design or {}).get("candidate_id") for e in session.execute(select(Experiment).where(Experiment.kind == "experiment")).scalars()]

    candidates, shared, _ = gather_readiness(session)
    state["readiness"] = assess(candidates, shared) if candidates else None

    catalog = load_catalog()
    letters = {d.id: d for d in catalog.domains}
    registered = {n for (n,) in session.execute(select(Dataset.name))}
    manifest = yaml.safe_load((MODULES_DIR.parent / "datasets" / "manifest.yaml").read_text(encoding="utf-8"))
    missing = []
    for d in manifest["datasets"]:
        if d["id"] in registered or d.get("method") == "api":
            continue
        waiting = [f"{letters[x].number:02d} {letters[x].name}" for x in d.get("domains", []) if x in letters]
        missing.append({"id": d["id"], "title": d["title"], "tier": d["tier"], "access": d["access"], "waiting_domains": waiting})
    state["missing_datasets"] = missing

    manifests = [m.model_dump(mode="json") for m in load_manifests()]
    runs = [{"id": r.id, "workflow_id": r.workflow_id, "state": r.state, "created_at": r.created_at.isoformat(), "module": r.workflow_id.split(".")[0]} for r in all_runs]
    state["programmes"] = programmes(manifests, runs)

    claims = list(session.execute(select(Claim).order_by(Claim.created_at.desc()).limit(200)).scalars())
    links: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for link in session.execute(select(EvidenceLink)).scalars():
        links[link.claim_id][str(link.relation)] += 1
    state["claims"] = [{"id": c.id, "statement": c.statement, "maturity": c.maturity, "status": c.status, "claim_type": c.claim_type, "next_step": c.next_step,
                        "created_at": c.created_at.isoformat(), "evidence": dict(links.get(c.id, {}))} for c in claims]
    state["counts"] = {"domains": len(catalog.domains), "implemented": sum(1 for d in catalog.domains if d.status.value != "planned"),
                       "datasets_registered": len(registered), "runs": len(all_runs), "claims": len(claims)}
    return state


def review(session, policy: dict[str, Any]) -> dict[str, Any]:
    state = gather(session)
    out = board(state, policy)
    readiness = state["readiness"]
    return {**out, "programmes": state["programmes"], "claims": state["claims"], "counts": state["counts"],
            "readiness_levels": readiness["levels"] if readiness else None,
            "limitations": [
                "Lanes are ordered by a stated policy, not a common score; items within a lane are ordered by that lane's own measure.",
                "Experiment value is Domain 08's expected information per cost, which rests on its priors and planning effects.",
                "A dataset's value here is how many domains list it, not what it would show.",
                "The engine recommends where to look; people decide, and nothing here starts work on its own.",
            ]}
