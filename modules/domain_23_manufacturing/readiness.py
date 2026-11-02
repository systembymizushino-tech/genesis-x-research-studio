"""Candidate-to-Development Readiness Model.

Each candidate (an AGE-X gene or a ranked experiment candidate) is scored against a ladder of criteria,
from a reproducible computational signal to safety and developability. Every criterion is ``met``,
``not_met``, ``contradicted`` (evidence against it) or ``no_source`` (the domain that would supply the
evidence is not built yet). A candidate's level is the highest rung whose criteria, and every rung below,
are met. Nothing is inferred: each status cites the run, result, experiment or graph edge it rests on, and
a criterion without a data source is never scored as met or failed.

``gather`` reads the platform's records; ``assess`` is a pure function of what it gathered, so the scoring
can be tested on its own.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

STATUSES = ("met", "not_met", "contradicted", "no_source")


@dataclass(frozen=True)
class Rung:
    level: int
    id: str
    title: str
    question: str
    source: str


LADDER: tuple[Rung, ...] = (
    Rung(0, "nominated", "Nominated", "Has the platform put this candidate forward?", "AGE-X gene-stability audit or the Experiment Value ranking"),
    Rung(1, "reproducible_signal", "Reproducible computational signal", "Was it selected in every leave-one-donor-out fold?", "Domain 02: aging.gene_stability_audit"),
    Rung(2, "survives_falsification", "Survives falsification", "Did it survive the pre-registered tests that apply to it?", "Domain 04: causal.falsification_battery"),
    Rung(3, "biological_plausibility", "Biological plausibility", "Does it have a human ortholog and independent ageing or disease annotation?", "Domain 03 reference index (GenAge, CellAge) and Domain 11 Hetionet"),
    Rung(4, "decisive_experiment", "Decisive experiment ready", "Is a powered experiment planned, with a released plate protocol?", "Domain 08 planned experiments and Domain 22 released protocols"),
    Rung(5, "experimental_support", "Experimental support", "Did a concluded experiment support it in the predicted direction?", "Domain 08 closed-loop conclusions"),
    Rung(6, "independent_replication", "Independent replication", "Has an independent cohort or source corroborated it?", "Falsification replication test; claim maturity E2 or higher"),
    Rung(7, "tractability", "Target tractability", "Can the human target be modulated (small molecule, antibody, other modality)?", "Domain 05 (Open Targets tractability): not built"),
    Rung(8, "chemical_matter", "Chemical matter", "Is any compound known to bind the human target?", "Domain 11 Hetionet compound-binds-gene edges (DrugBank-derived)"),
    Rung(9, "safety_developability", "Safety and developability", "Are liabilities, synthesis, IP and regulatory path assessed?", "Domains 07 (safety) and 23 manufacturing data: not built"),
)

STABILITY_TESTS = ("label_permutation_stability", "matched_random_gene_sets", "sex_confounding")


def _crit(rung: Rung, status: str, summary: str, evidence: list[dict[str, Any]] | None = None, next_step: str | None = None) -> dict[str, Any]:
    assert status in STATUSES
    return {"level": rung.level, "id": rung.id, "title": rung.title, "question": rung.question, "source": rung.source, "status": status,
            "summary": summary, "evidence": evidence or [], "next_step": next_step}


def assess_candidate(symbol: str, facts: dict[str, Any], shared: dict[str, Any]) -> dict[str, Any]:
    """Score one candidate. ``facts`` are about this gene; ``shared`` holds platform-wide results (falsification, run ids)."""
    L = {r.id: r for r in LADDER}
    crits: list[dict[str, Any]] = []
    sources = facts.get("nominated_by", [])
    crits.append(_crit(L["nominated"], "met", f"Put forward by {', '.join(sources)}.", [{"kind": "nomination", "ref": s} for s in sources]))

    # 1. Reproducible signal.
    k, n = facts.get("selected_folds"), shared.get("n_folds")
    ev = [{"kind": "workflow_run", "ref": shared.get("stability_run_id"), "detail": f"selected in {k} of {n} folds"}] if k is not None and n else []
    if k is None or not n:
        crits.append(_crit(L["reproducible_signal"], "not_met", "No gene-stability audit has selected it.", ev, "Run aging.gene_stability_audit."))
    elif k >= n:
        crits.append(_crit(L["reproducible_signal"], "met", f"Selected in all {n} leave-one-donor-out folds (mean rank {facts.get('mean_rank', 0):.0f}).", ev))
    else:
        crits.append(_crit(L["reproducible_signal"], "not_met", f"Selected in {k} of {n} folds.", ev,
                           "Selection must hold in every fold; more donors would show whether it does."))

    # 2. Falsification (the gene-list-level tests apply to every AGE-X candidate).
    fals = shared.get("falsification")
    if not fals:
        crits.append(_crit(L["survives_falsification"], "not_met", "No falsification battery has been run.", [], "Run causal.falsification_battery."))
    else:
        tests = {t["id"]: t for t in fals["tests"] if t["id"] in STABILITY_TESTS}
        ev = [{"kind": "falsification_test", "ref": fals["result_id"], "detail": f"{t['id']}: {t['verdict']}" + ("" if t.get("p_value") is None else f" (p = {t['p_value']:.3g})")}
              for t in tests.values()]
        falsified = [t for t in tests.values() if t["verdict"] == "falsified"]
        missing = [t for t in STABILITY_TESTS if t not in tests or tests[t]["verdict"] == "not_run"]
        if falsified:
            crits.append(_crit(L["survives_falsification"], "contradicted",
                               "Falsified: " + "; ".join(f"{t['title'] if t.get('title') else t['id']}" for t in falsified) + ".", ev,
                               "Only new data can lift this: an independent cohort, or more donors so that the every-fold list beats shuffled labels."))
        elif missing:
            crits.append(_crit(L["survives_falsification"], "not_met", f"Not yet tested: {', '.join(missing)}.", ev, "Run the full falsification battery."))
        else:
            crits.append(_crit(L["survives_falsification"], "met", "Survived every applicable pre-registered test.", ev))

    # 3. Plausibility: a human ortholog and at least one independent annotation.
    human = facts.get("human_orthologs", [])
    aging = facts.get("aging_annotations", [])
    diseases = facts.get("diseases", [])
    ev = [{"kind": "ortholog", "ref": h} for h in human] + [{"kind": "annotation", "ref": a} for a in aging] + [{"kind": "hetionet_disease", "ref": d} for d in diseases[:8]]
    if not human:
        crits.append(_crit(L["biological_plausibility"], "not_met", "No human ortholog in the reference index.", ev, "Without a human ortholog it cannot become a human target."))
    elif aging or diseases:
        parts = ([f"ageing annotation ({', '.join(aging)})"] if aging else []) + ([f"{len(diseases)} Hetionet disease association{'s' if len(diseases) != 1 else ''}"] if diseases else [])
        crits.append(_crit(L["biological_plausibility"], "met", f"Human ortholog {', '.join(human)}; {' and '.join(parts)}.", ev))
    else:
        crits.append(_crit(L["biological_plausibility"], "not_met", f"Human ortholog {', '.join(human)}, but no ageing annotation or disease association.", ev,
                           "Look for independent evidence (literature, GWAS) before investing in experiments."))

    # 4. Decisive experiment: planned with power, and a released plate protocol.
    planned = facts.get("experiments", [])
    live = [e for e in planned if e["status"] != "concluded"]
    released = [p for p in facts.get("protocols", []) if p["status"] == "released"]
    ev = [{"kind": "experiment", "ref": e["id"], "detail": f"{e['status']}, planned power {e.get('power', 0):.0%}"} for e in planned] + \
         [{"kind": "plate_protocol", "ref": p["id"], "detail": p["status"]} for p in facts.get("protocols", [])]
    threshold = float(shared.get("power_threshold", 0.8))
    powered = [e for e in planned if (e.get("power") or 0) >= threshold]
    if powered and (released or any(e["status"] == "concluded" for e in powered)):
        crits.append(_crit(L["decisive_experiment"], "met", f"{len(powered)} powered experiment(s); {len(released)} released plate protocol(s).", ev))
    elif powered:
        crits.append(_crit(L["decisive_experiment"], "not_met", "A powered experiment is planned; no plate protocol has been released for it.", ev,
                           "Store its plate on the Lab page and have a reviewer approve release."))
    else:
        rank = facts.get("candidate_rank")
        crits.append(_crit(L["decisive_experiment"], "not_met", "No powered experiment is planned." + (f" It is candidate #{rank} on the Experiment Value ranking." if rank else ""), ev,
                           "Plan the experiment from the Experiment Value ranking, then release its plate." if rank else "Rank it with experiments.value_ranking."))

    # 5. Experimental support.
    concluded = [e for e in planned if e["status"] == "concluded" and e.get("outcome")]
    ev = [{"kind": "experiment", "ref": e["id"], "detail": f"{e['outcome']}, p = {e.get('p_value')}, direction {'as predicted' if e.get('direction_matches') else 'not as predicted' if e.get('direction_matches') is False else 'not pre-registered'}"} for e in concluded]
    if any(e["outcome"] == "positive" and e.get("direction_matches") is not False for e in concluded):
        crits.append(_crit(L["experimental_support"], "met", "A concluded experiment supports it.", ev))
    elif concluded:
        crits.append(_crit(L["experimental_support"], "contradicted", "Concluded experiments did not support it.", ev, "Record why, and decide whether to retire the candidate."))
    else:
        crits.append(_crit(L["experimental_support"], "not_met", "No concluded experiment.", ev, "Run the planned experiment and record the measurements."))

    # 6. Independent replication.
    rep = (fals or {}).get("replication")
    claims = facts.get("claims", [])
    ev = [{"kind": "claim", "ref": c["id"], "detail": f"maturity {c['maturity']}"} for c in claims]
    if rep:
        ev.append({"kind": "falsification_test", "ref": (fals or {}).get("result_id"), "detail": f"independent_replication: {rep}"})
    if any(c["maturity"] in ("E2", "E3", "E4", "E5") for c in claims) or rep == "survived":
        crits.append(_crit(L["independent_replication"], "met", "Corroborated by an independent source.", ev))
    elif rep == "falsified":
        crits.append(_crit(L["independent_replication"], "contradicted", "The independent cohort did not reproduce the signal.", ev))
    else:
        crits.append(_crit(L["independent_replication"], "not_met", "No independent cohort or source yet.", ev,
                           "Register an independent cohort (for example the Tabula Muris Senis all-tissue download) and rerun the replication test."))

    # 7. Tractability: Domain 05 is not built.
    crits.append(_crit(L["tractability"], "no_source", "No tractability data: Domain 05 (Open Targets, HPA, GTEx) is not built.", [],
                       "Register the tier-2 download so Domain 05 can be built."))

    # 8. Chemical matter: compounds binding the human ortholog in Hetionet.
    compounds = facts.get("compounds", [])
    ev = [{"kind": "hetionet_compound", "ref": c} for c in compounds[:10]]
    if facts.get("graph_available") is False:
        crits.append(_crit(L["chemical_matter"], "no_source", "The Hetionet reference graph is not built.", [], "Run knowledge.build_reference_graph."))
    elif compounds:
        crits.append(_crit(L["chemical_matter"], "met", f"{len(compounds)} compound(s) bind the human target in Hetionet (DrugBank-derived; binding, not potency or selectivity).", ev))
    else:
        crits.append(_crit(L["chemical_matter"], "not_met", "No compound binds the human target in Hetionet.", ev, "A chemistry campaign would start from nothing (Domain 06)."))

    # 9. Safety, developability, manufacturing, IP, regulatory: no sources.
    crits.append(_crit(L["safety_developability"], "no_source", "No safety, synthesis, IP or regulatory data: Domain 07 and the manufacturing data are not built.", []))

    level = 0
    for c in crits[1:]:
        if c["status"] != "met":
            break
        level = c["level"]
    blocker = next((c for c in crits[1:] if c["status"] != "met"), None)
    contradicted = [c["id"] for c in crits if c["status"] == "contradicted"]
    return {"symbol": symbol, "level": level, "level_title": LADDER[level].title, "blocker": blocker["id"] if blocker else None,
            "blocker_status": blocker["status"] if blocker else None, "next_step": blocker["next_step"] if blocker else None,
            "contradicted": contradicted, "met_above_level": [c["id"] for c in crits if c["status"] == "met" and c["level"] > level + 1],
            "criteria": crits, "facts": {k: v for k, v in facts.items() if k in ("selected_folds", "mean_rank", "human_orthologs", "aging_annotations", "candidate_rank")}}


def assess(candidates: dict[str, dict[str, Any]], shared: dict[str, Any]) -> dict[str, Any]:
    """Score every candidate and summarise the portfolio: levels, blockers and the action that would move the most."""
    rows = [assess_candidate(sym, facts, shared) for sym, facts in sorted(candidates.items())]
    rows.sort(key=lambda r: (-r["level"], r["facts"].get("candidate_rank") or 999, -(r["facts"].get("selected_folds") or 0), r["symbol"]))
    levels = Counter(r["level"] for r in rows)
    blockers = Counter(r["blocker"] for r in rows if r["blocker"])
    status_by_rung = {rung.id: dict(Counter(next(c["status"] for c in r["criteria"] if c["id"] == rung.id) for r in rows)) for rung in LADDER}
    top = blockers.most_common(1)[0] if blockers else None
    lever = None
    if top:
        rung = next(r for r in LADDER if r.id == top[0])
        example = next(r for r in rows if r["blocker"] == top[0])
        lever = {"criterion": rung.id, "title": rung.title, "candidates_blocked": top[1], "of": len(rows), "action": example["next_step"],
                 "status": example["blocker_status"]}
    return {
        "ladder": [{"level": r.level, "id": r.id, "title": r.title, "question": r.question, "source": r.source} for r in LADDER],
        "levers": levers(rows),
        "candidates": rows, "n_candidates": len(rows),
        "levels": {str(k): levels.get(k, 0) for k in range(len(LADDER))},
        "blockers": dict(blockers), "status_by_criterion": status_by_rung, "highest_leverage": lever,
        "limitations": [
            "Levels are an organisational summary of linked evidence, not a probability of success or a regulatory grade.",
            "Gene-list-level falsification verdicts apply to every AGE-X candidate; they do not test any single gene.",
            "Hetionet compound binding comes from DrugBank and similar sources; it says nothing about potency, selectivity or safety.",
            "Criteria whose domain is not built (tractability, safety, manufacturing, IP, regulatory) are shown as having no source, never as passed or failed.",
        ],
    }


def level_if(criteria: list[dict[str, Any]], lifted: set[str]) -> int:
    """The level a candidate would reach if the ``lifted`` criteria were met (no_source rungs stay unmet)."""
    level = 0
    for c in criteria[1:]:
        if not (c["status"] == "met" or (c["id"] in lifted and c["status"] != "no_source")):
            break
        level = c["level"]
    return level


def levers(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What-if: for each criterion, how many candidates would rise, and how far, if it were met for all of them.

    A thought experiment about where evidence would matter, not a forecast: lifting a criterion needs real data.
    """
    out = []
    for rung in LADDER[1:]:
        gains = [(level_if(r["criteria"], {rung.id}) - r["level"]) for r in rows]
        risen = sum(1 for g in gains if g > 0)
        if risen == 0:
            continue
        new_levels = Counter(r["level"] + g for r, g in zip(rows, gains, strict=True))
        out.append({"criterion": rung.id, "title": rung.title, "level": rung.level, "candidates_rising": risen, "mean_gain": sum(gains) / max(len(rows), 1),
                    "max_level_after": max(new_levels), "levels_after": {str(k): new_levels.get(k, 0) for k in range(len(LADDER))}})
    return sorted(out, key=lambda x: (-x["candidates_rising"], -x["mean_gain"]))


# --- Reading the platform's records -----------------------------------------------------------------

def gather(session) -> tuple[dict[str, dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """Collect every fact the ladder uses. Returns candidates, shared results and the source records used."""
    from sqlalchemy import select

    from genesis_x_core.storage.orm import Claim, Experiment
    from modules.domain_03_omni_genome_x.service import open_index, stability_genes
    from modules.domain_04_causal_biology import service as causal
    from modules.domain_08_experimental_science import service as experiments

    sources: list[dict[str, Any]] = []
    shared: dict[str, Any] = {}
    candidates: dict[str, dict[str, Any]] = {}

    stable = stability_genes(session, None, 1)
    if stable:
        shared |= {"n_folds": stable["n_folds"], "stability_run_id": stable["run_id"]}
        sources.append({"kind": "workflow_run", "id": stable["run_id"], "what": "aging.gene_stability_audit"})
        for g in stable["genes"]:
            if g["selected_folds"] >= stable["n_folds"]:
                candidates[g["symbol"]] = {"nominated_by": ["AGE-X every-fold genes"], "selected_folds": g["selected_folds"], "mean_rank": g["mean_selection_rank"]}
        all_folds = {g["symbol"]: g for g in stable["genes"]}
    else:
        all_folds = {}

    ranking = experiments.ranking(session, None)
    if ranking:
        sources.append({"kind": "result", "id": ranking["result_id"], "what": "experiments.value_ranking"})
        for c in ranking["candidates"]:
            gene = c.get("gene")
            if not gene:
                continue
            entry = candidates.setdefault(gene, {"nominated_by": []})
            entry["nominated_by"] = [*entry["nominated_by"], f"Experiment Value candidate #{c['rank']}"]
            entry["candidate_rank"] = c["rank"]
            if gene in all_folds:
                entry.setdefault("selected_folds", all_folds[gene]["selected_folds"])
                entry.setdefault("mean_rank", all_folds[gene]["mean_selection_rank"])

    fals = causal.report(session, None)
    if fals:
        shared["falsification"] = {"result_id": fals["result_id"], "tests": [{"id": t["id"], "title": t.get("title"), "verdict": t.get("verdict"), "p_value": t.get("p_value")} for t in fals["tests"]],
                                   "replication": next((t.get("verdict") for t in fals["tests"] if t["id"] == "independent_replication"), None)}
        sources.append({"kind": "result", "id": fals["result_id"], "what": "causal.falsification_battery"})

    index = open_index(session)
    graph = None
    try:
        from modules.domain_11_knowledge_graph.workflows import open_graph

        opened = open_graph(session)
        graph = opened[0] if opened else None
        if opened:
            sources.append({"kind": "result", "id": opened[1].id, "what": "knowledge.build_reference_graph"})
    except Exception:  # an unreadable graph file is reported as absent
        graph = None
    if index:
        sources.append({"kind": "result", "id": index[1].id, "what": "genomics.build_reference_index"})

    exps = list(session.execute(select(Experiment).where(Experiment.kind == "experiment")).scalars())
    protocols = list(session.execute(select(Experiment).where(Experiment.kind == "plate_protocol")).scalars())
    claim_ids = {}
    for sym, facts in candidates.items():
        if index:
            detail = index[0].gene_detail(sym)
            facts["human_orthologs"] = [o["symbol"] for o in (detail or {}).get("orthologs", [])]
            facts["aging_annotations"] = sorted({a.get("source", str(a)) if isinstance(a, dict) else str(a) for a in (detail or {}).get("aging", [])})
            entrez = [o["entrez"] for o in (detail or {}).get("orthologs", []) if o.get("entrez")]
        else:
            facts["human_orthologs"], facts["aging_annotations"], entrez = [], [], []
        facts["graph_available"] = graph is not None
        if graph is not None:
            nodes = graph.genes_by_entrez(entrez)
            diseases, compounds = set(), set()
            for node in nodes.values():
                for nb in graph.neighbors(node["id"], ["DaG", "CbG"], limit=200):
                    (diseases if nb["metaedge"] == "DaG" else compounds).add(nb["node"]["name"])
            facts["diseases"], facts["compounds"] = sorted(diseases), sorted(compounds)
        mine = [e for e in exps if (e.design or {}).get("gene") == sym]
        facts["experiments"] = []
        for e in mine:
            conclusion = (e.design or {}).get("conclusion") or {}
            analysis = conclusion.get("analysis") or {}
            facts["experiments"].append({"id": e.id, "status": e.status, "power": (e.design or {}).get("planned_power"), "outcome": analysis.get("outcome"),
                                         "p_value": analysis.get("p_value"), "direction_matches": analysis.get("direction_matches")})
            if conclusion.get("claim_id"):
                claim_ids.setdefault(sym, []).append(conclusion["claim_id"])
        mine_ids = {e.id for e in mine}
        facts["protocols"] = [{"id": p.id, "status": p.status} for p in protocols if (p.design or {}).get("source_experiment_id") in mine_ids]
        facts["claims"] = [{"id": c.id, "maturity": c.maturity} for c in (session.get(Claim, cid) for cid in claim_ids.get(sym, [])) if c is not None]
    return candidates, shared, sources
