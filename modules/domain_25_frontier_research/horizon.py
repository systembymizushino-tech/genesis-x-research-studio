"""The horizon register: frontier directions with advance and kill criteria, evaluated against the records.

``evaluate_entry`` is pure: given the register entry and the facts gathered from the platform it returns
each criterion's status:

``met`` / ``not_met``         for an advance criterion,
``triggered`` / ``not_triggered``  for a kill criterion,
``no_source``                the domain that would supply the evidence is not built,
``needs_person``             a manual criterion; never scored automatically.

Kill criteria are combined with ``all`` (every evaluable one must trigger) and advance criteria with ``all``
too. An entry is flagged for review when its kill set triggers or its advance set is met; its status only
changes when a person edits the register.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REGISTER = Path(__file__).with_name("horizon.yaml")
STATUSES = ("proposed", "watching", "exploring", "paused", "retired", "adopted")


def load_register(path: Path | None = None) -> list[dict[str, Any]]:
    data = yaml.safe_load((path or REGISTER).read_text(encoding="utf-8"))
    entries = data["entries"]
    ids = [e["id"] for e in entries]
    if len(set(ids)) != len(ids):
        raise ValueError("Horizon entries must have unique ids.")
    for e in entries:
        if e["status"] not in STATUSES:
            raise ValueError(f"{e['id']}: status '{e['status']}' is not one of {STATUSES}.")
        if not e.get("advance_when") or not e.get("kill_when"):
            raise ValueError(f"{e['id']}: every entry needs advance and kill criteria.")
    return entries


def _criterion(c: dict[str, Any], facts: dict[str, Any], *, kill: bool) -> dict[str, Any]:
    kind = c["kind"]
    yes, no = ("triggered", "not_triggered") if kill else ("met", "not_met")
    out = {"kind": kind, "text": c["text"], "evidence": []}

    def done(status: str, summary: str, evidence: list[str] | None = None) -> dict[str, Any]:
        return out | {"status": status, "summary": summary, "evidence": evidence or []}

    if kind == "manual":
        return done("needs_person", "Needs a person's judgement; not scored automatically.")
    if kind in ("quantum_advantage_found", "quantum_no_advantage"):
        q = facts.get("quantum")
        if not q:
            return done("no_source", "No quantum advantage report yet (workflow quantum.advantage_verification).")
        found = int(q.get("advantage_found") or 0)
        ev = [q["result_id"]]
        detail = f"{q.get('benchmarks', 0)} benchmarks, up to {q.get('max_qubits', '?')} qubits; advantage found in {found}."
        if kind == "quantum_advantage_found":
            return done(yes if found > 0 else no, detail, ev)
        return done(yes if found == 0 and q.get("benchmarks", 0) > 0 else no, detail + (f" Scope: {c['scope']}." if c.get("scope") else ""), ev)
    if kind in ("falsification_survived", "falsification_falsified"):
        f = facts.get("falsification")
        if not f:
            return done("no_source", "No falsification battery has been run.")
        t = next((t for t in f["tests"] if t["id"] == c["test"]), None)
        if t is None or t["verdict"] == "not_run":
            return done(no, f"{c['test']} has not been run.", [f["result_id"]])
        want = "survived" if kind == "falsification_survived" else "falsified"
        p = "" if t.get("p_value") is None else f" (p = {t['p_value']:.3g})"
        return done(yes if t["verdict"] == want else no, f"{c['test']}: {t['verdict']}{p}.", [f["result_id"]])
    if kind == "optimizer_beats_random":
        b = facts.get("optimizer_benchmark")
        if not b:
            return done("no_source", "No optimiser benchmark yet (workflow lab.optimizer_benchmark).")
        wins = all(v["lower_median_regret"] == "gp_ei" for v in b["verdicts"])
        return done(yes if wins else no, "; ".join(f"{v['function']}: GP better in {v['gp_ei_better_in']}" for v in b["verdicts"]), [b["result_id"]])
    if kind in ("campaign_improves", "campaign_no_improvement"):
        camps = facts.get("campaigns", [])
        if not camps:
            return done(no, "No optimisation campaign has recorded measurements yet.")
        need = int(c.get("min_measurements", 1))
        if kind == "campaign_improves":
            good = [x for x in camps if x["measured"] >= need and x["improved"]]
            return done(yes if good else no, f"{len(good)} of {len(camps)} campaign(s) with at least {need} measurements improved on their start.", [x["id"] for x in good])
        closed = [x for x in camps if x["status"] == "concluded" and x["measured"] > x["initial_points"]]
        bad = [x for x in closed if not x["improved_after_start"]]
        return done(yes if closed and len(bad) == len(closed) else no, f"{len(closed)} completed campaign(s); {len(bad)} ended no better than their start.", [x["id"] for x in bad])
    if kind == "module_built":
        status = facts.get("modules", {}).get(int(c["domain"]))
        if status is None or status == "planned":
            return done("no_source", f"Domain {int(c['domain']):02d} is not built.")
        return done(yes, f"Domain {int(c['domain']):02d} is {status.replace('_', ' ')}.")
    if kind == "conformal_finite":
        conf = facts.get("conformal")
        donors = conf["n_donors"] if conf else facts.get("agex_donors")
        if donors is None:
            return done("no_source", "No AGE-X donor count yet.")
        from genesis_x_validation.conformal import min_calibration_size

        need = min_calibration_size(float(c["alpha"])) + 1
        return done(yes if donors >= need else no, f"{donors} donors; a finite set at alpha = {c['alpha']} needs at least {need}.",
                    [conf["result_id"]] if conf else [])
    return done("needs_person", f"Unknown criterion kind '{kind}'; treated as needing a person.")


def evaluate_entry(entry: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    advance = [_criterion(c, facts, kill=False) for c in entry["advance_when"]]
    kill = [_criterion(c, facts, kill=True) for c in entry["kill_when"]]
    auto_kill = [k for k in kill if k["status"] in ("triggered", "not_triggered")]
    auto_adv = [a for a in advance if a["status"] in ("met", "not_met")]
    kill_triggered = bool(auto_kill) and all(k["status"] == "triggered" for k in auto_kill) and not any(k["status"] == "needs_person" for k in kill)
    kill_partial = sum(1 for k in kill if k["status"] == "triggered")
    advance_met = bool(auto_adv) and all(a["status"] == "met" for a in advance)
    flag = "kill_criteria_triggered" if kill_triggered else "advance_criteria_met" if advance_met else None
    return {"id": entry["id"], "title": entry["title"], "short": entry.get("short") or entry["title"], "field": entry["field"], "domains": entry["domains"], "status": entry["status"],
            "question": entry["question"], "notes": entry.get("notes"), "advance": advance, "kill": kill,
            "advance_met": sum(1 for a in advance if a["status"] == "met"), "advance_total": len(advance),
            "kill_triggered": kill_partial, "kill_total": len(kill), "review_flag": flag,
            "review_reason": None if flag is None else ("Every kill criterion has triggered: a person should decide whether to pause or retire it."
                                                        if flag == "kill_criteria_triggered" else "Every advance criterion is met: a person should decide whether to move it forward.")}


def review(entries: list[dict[str, Any]], facts: dict[str, Any]) -> dict[str, Any]:
    rows = [evaluate_entry(e, facts) for e in entries]
    return {"entries": rows, "n_entries": len(rows), "flags": {r["id"]: r["review_flag"] for r in rows if r["review_flag"]},
            "limitations": [
                "Criteria are evaluated against this platform's records only; outside literature is not read.",
                "A triggered kill criterion flags a review; the status changes only when a person edits the register.",
                "Manual criteria are listed but never scored automatically.",
            ]}


def gather(session) -> dict[str, Any]:
    """Facts the criteria read: quantum report, falsification verdicts, optimiser benchmark, campaigns, module statuses, donors."""
    import json

    from sqlalchemy import select

    from genesis_x_core.storage.orm import Experiment, Observation, Result
    from genesis_x_provenance import resolve_uri
    from modules.domain_04_causal_biology import service as causal
    from modules.registry import load_manifests

    def latest(result_type: str) -> tuple[dict[str, Any], Result] | None:
        for row in session.execute(select(Result).where(Result.result_type == result_type).order_by(Result.created_at.desc()).limit(5)).scalars():
            try:
                path = resolve_uri(row.payload_uri)
            except ValueError:
                continue
            if path.is_file():
                return json.loads(path.read_text(encoding="utf-8")), row
        return None

    facts: dict[str, Any] = {"modules": {m.number: m.status.value for m in load_manifests()}}
    q = latest("quantum_advantage_report")
    if q:
        report, row = q
        facts["quantum"] = {"result_id": row.id, "advantage_found": report["summary"].get("advantage_found", 0), "benchmarks": report["summary"].get("benchmarks", 0),
                            "max_qubits": max((b.get("qubits", 0) for b in report.get("benchmarks", [])), default=0)}
    f = causal.report(session, None)
    if f:
        facts["falsification"] = {"result_id": f["result_id"], "tests": [{"id": t["id"], "verdict": t.get("verdict"), "p_value": t.get("p_value")} for t in f["tests"]]}
    b = latest("lab_optimizer_benchmark")
    if b:
        facts["optimizer_benchmark"] = {"result_id": b[1].id, "verdicts": b[0]["verdicts"]}
    camps = []
    for e in session.execute(select(Experiment).where(Experiment.kind == "optimization_campaign")).scalars():
        obs = [o for o in session.execute(select(Observation).where(Observation.experiment_id == e.id).order_by(Observation.recorded_at)).scalars()
               if o.quality_status == "passed" and o.value is not None]
        if not obs:
            continue
        maximise = (e.design or {}).get("objective", {}).get("direction") == "maximize"
        vals = [o.value for o in obs]
        best = max(vals) if maximise else min(vals)
        init = int((e.design or {}).get("initial_points", 1))
        start = vals[:init]
        start_best = (max(start) if maximise else min(start)) if start else None
        camps.append({"id": e.id, "status": e.status, "measured": len(vals), "initial_points": init,
                      "improved": len(vals) > 1 and best != vals[0], "improved_after_start": start_best is not None and len(vals) > init and best != start_best})
    facts["campaigns"] = camps
    c = latest("frontier_conformal_agex")
    if c:
        facts["conformal"] = {"result_id": c[1].id, "n_donors": c[0]["n_donors"]}
    else:
        p = latest("age_x_pseudobulk_evaluation")
        if p:
            facts["agex_donors"] = int(p[0].get("metrics", {}).get("n") or 0) or None
    return facts
