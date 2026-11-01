"""Discovery Lineage Graph (Domain K additional module).

Every object the platform produces is connected to what it came from: dataset versions feed
workflow runs, runs produce results and model versions, results and runs are cited by evidence
sources, and sources support or contradict claims. The graph is derived from the records
themselves on every request, so it cannot drift from them.
"""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.storage.orm import Claim, Dataset, DatasetVersion, EvidenceLink, EvidenceSource, ModelEvaluation, ModelVersion, Result, WorkflowRun


def _walk_ids(value: Any) -> set[str]:
    """Every platform identifier mentioned anywhere in a JSON value (lineage, inputs, parameters)."""
    out: set[str] = set()
    if isinstance(value, dict):
        for v in value.values():
            out |= _walk_ids(v)
    elif isinstance(value, list):
        for v in value:
            out |= _walk_ids(v)
    elif isinstance(value, str) and "_" in value and len(value) <= 40 and value.split("_", 1)[0] in {"dsv", "run", "res", "mdv", "ds", "clm"}:
        out.add(value)
    return out


def build(session: Session, *, limit_runs: int = 500) -> dict[str, Any]:
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, str]] = []

    def node(node_id: str, kind: str, label: str, **extra: Any) -> None:
        nodes.setdefault(node_id, {"id": node_id, "kind": kind, "label": label, **extra})

    def edge(source: str, target: str, relation: str) -> None:
        edges.append({"source": source, "target": target, "relation": relation})

    for d in session.execute(select(Dataset)).scalars():
        node(d.id, "dataset", d.name, license=d.license)
        for v in d.versions:
            node(v.id, "dataset_version", f"{d.name} {v.version}", uri=v.uri, sha256=v.checksum_sha256)
            edge(d.id, v.id, "has_version")
    runs = list(session.execute(select(WorkflowRun).order_by(WorkflowRun.created_at.desc()).limit(limit_runs)).scalars())
    run_ids = {r.id for r in runs}
    for r in runs:
        node(r.id, "run", r.workflow_id, state=r.state, created_at=r.created_at.isoformat(), requested_by=r.requested_by)
        for ref in _walk_ids({"inputs": r.inputs, "parameters": r.parameters}):
            if ref in nodes or ref.startswith("dsv_"):
                edge(ref, r.id, "input_to")
    for res in session.execute(select(Result)).scalars():
        if res.run_id and res.run_id not in run_ids:
            continue
        node(res.id, "result", res.result_type, uri=res.payload_uri, sha256=res.payload_sha256)
        if res.run_id:
            edge(res.run_id, res.id, "produced")
        for ref in _walk_ids(res.lineage):
            if ref != res.run_id and ref != res.id:
                edge(ref, res.id, "derived_from")
    for mv in session.execute(select(ModelVersion)).scalars():
        node(mv.id, "model_version", f"{mv.model.name} {mv.version}", lifecycle=mv.lifecycle)
        for ref in mv.training_data or []:
            edge(ref, mv.id, "trained_on")
    for ev in session.execute(select(ModelEvaluation)).scalars():
        if ev.workflow_run_id:
            edge(ev.workflow_run_id, ev.model_version_id, "evaluated")
    sources = {s.id: s for s in session.execute(select(EvidenceSource)).scalars()}
    for s in sources.values():
        node(s.id, "evidence_source", s.citation[:80], source_type=s.source_type)
        if s.dataset_version_id:
            edge(s.dataset_version_id, s.id, "cited_by")
        if s.uri and s.uri.startswith("results://"):
            run = s.uri.removeprefix("results://").split("/", 1)[0]
            if run in run_ids:
                edge(run, s.id, "cited_by")
    for c in session.execute(select(Claim)).scalars():
        node(c.id, "claim", c.statement[:100], maturity=c.maturity, status=c.status)
    for link in session.execute(select(EvidenceLink)).scalars():
        if link.source_id in sources:
            edge(link.source_id, link.claim_id, str(link.relation))
    # Keep edges whose ends exist (inputs may reference deleted or unseen objects).
    edges = [e for e in edges if e["source"] in nodes and e["target"] in nodes]
    unique = {(e["source"], e["target"], e["relation"]): e for e in edges}
    kinds = defaultdict(int)
    for n in nodes.values():
        kinds[n["kind"]] += 1
    return {"nodes": list(nodes.values()), "edges": list(unique.values()), "counts": dict(kinds)}


def trace(graph: dict[str, Any], object_id: str, *, direction: str = "both") -> dict[str, Any]:
    """Everything upstream (what it came from) and downstream (what was built on it) of one object."""
    up: dict[str, list[dict[str, str]]] = defaultdict(list)
    down: dict[str, list[dict[str, str]]] = defaultdict(list)
    for e in graph["edges"]:
        down[e["source"]].append(e)
        up[e["target"]].append(e)

    def walk(adjacency: dict[str, list[dict[str, str]]], key: str) -> tuple[set[str], list[dict[str, str]]]:
        seen = {object_id}
        kept = []
        queue = deque([object_id])
        while queue:
            current = queue.popleft()
            for e in adjacency.get(current, []):
                kept.append(e)
                nxt = e[key]
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        return seen - {object_id}, kept

    upstream, up_edges = walk(up, "source") if direction in ("both", "up") else (set(), [])
    downstream, down_edges = walk(down, "target") if direction in ("both", "down") else (set(), [])
    by_id = {n["id"]: n for n in graph["nodes"]}
    keep = upstream | downstream | {object_id}
    return {
        "object": by_id.get(object_id),
        "upstream": [by_id[i] for i in upstream if i in by_id],
        "downstream": [by_id[i] for i in downstream if i in by_id],
        "nodes": [by_id[i] for i in keep if i in by_id],
        "edges": up_edges + down_edges,
    }
