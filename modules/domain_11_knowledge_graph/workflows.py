"""Workflow ``knowledge.build_reference_graph`` and lookup of the current reference graph."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from genesis_x_core.errors import ReadinessError
from genesis_x_provenance import resolve_uri
from genesis_x_core.storage.db import session_scope
from genesis_x_core.storage.orm import Dataset, DatasetVersion, Result
from genesis_x_knowledge_graph.reference_graph import REQUIRED, SOURCES, ReferenceGraph, build_graph
from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from modules.domain_11_knowledge_graph.config import defaults
from genesis_x_workflows.results import record_result, write_json

RESULT_TYPE = "knowledge_reference_graph"
LIMITATIONS = [
    "Hetionet v1.0 integrates 29 public resources as of 2017; newer findings are missing and each edge keeps its source's curation biases.",
    "Hetionet genes are human; mouse genes reach it through MGI orthologs.",
    "A path between two nodes shows that published relationships connect them, not that one causes the other.",
]

_cache: dict[tuple[str, float], ReferenceGraph] = {}
_lock = threading.Lock()


def open_graph(session: Session) -> tuple[ReferenceGraph, Result] | None:
    row = session.execute(select(Result).where(Result.result_type == RESULT_TYPE).order_by(Result.created_at.desc())).scalars().first()
    if row is None:
        return None
    try:
        path = resolve_uri(row.payload_uri)
    except ValueError:
        return None
    if not path.is_file():
        return None
    key = (str(path), path.stat().st_mtime)
    with _lock:
        graph = _cache.get(key)
        if graph is None:
            for old_key, old in list(_cache.items()):
                if old_key[0] == key[0]:
                    old.close()
                    del _cache[old_key]
            graph = _cache[key] = ReferenceGraph(path)
    return graph, row


def step_locate(ctx: StepContext) -> dict[str, Any]:
    from genesis_x_data.registry import resolve_version_path, verify_checksum

    found: dict[str, Any] = {}
    missing: list[str] = []
    with session_scope(ctx.factory) as session:
        for key, (name, _what) in SOURCES.items():
            dataset = session.execute(select(Dataset).where(Dataset.name == name)).scalar_one_or_none()
            version = (session.execute(select(DatasetVersion).where(DatasetVersion.dataset_id == dataset.id).order_by(DatasetVersion.created_at.desc())).scalars().first()
                       if dataset else None)
            if version is None:
                missing.append(name)
                continue
            check = verify_checksum(version)
            if version.checksum_sha256 and not check.get("verified"):
                raise ReadinessError(f"Registered file for '{name}' does not match its checksum.", details=check)
            found[key] = {"dataset": name, "dataset_version_id": version.id, "version": version.version, "uri": version.uri, "sha256": version.checksum_sha256,
                          "path": str(resolve_version_path(version))}
    absent = [SOURCES[k][0] for k in REQUIRED if k not in found]
    if absent:
        raise ReadinessError(f"Hetionet is not registered ({', '.join(absent)}). Run: genesis-x data fetch --only hetionet,hetionet_nodes --register",
                             details={"missing": missing})
    ctx.log(f"{len(found)} sources; missing {missing}")
    return {"sources": found, "missing": missing}


def step_build(ctx: StepContext) -> dict[str, Any]:
    located = ctx.upstream["locate_sources"]["sources"]
    paths = {k: Path(v["path"]) for k, v in located.items()}
    out = ctx.workdir / "reference-graph.sqlite"
    provenance = {k: {kk: vv for kk, vv in v.items() if kk != "path"} for k, v in located.items()}
    meta = build_graph(paths, out, provenance=provenance, log=ctx.log)
    passport = build_passport(inputs=list(paths.values()), outputs=[out], configuration={"sources": sorted(paths)}, limitations=LIMITATIONS,
                              establishes=["Which published relationships connect genes, compounds, diseases, pathways, anatomy and cell types."],
                              does_not_establish=["Causal mechanisms or the strength of any relationship."],
                              workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id)
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type=RESULT_TYPE, path=out, summary={"counts": meta["counts"], "skipped": meta["skipped"], "built_at": meta["built_at"]},
                  lineage={"sources": provenance})
    return {"counts": meta["counts"], "skipped": meta["skipped"]}


def register() -> None:
    register_workflow(WorkflowDef(
        id="knowledge.build_reference_graph", version="1.0", title="Build the reference knowledge graph (Hetionet, Cell Ontology, UBERON, GO)", module="knowledge-graph",
        default_parameters=defaults("knowledge.build_reference_graph"),
        steps=(StepDef("locate_sources", step_locate), StepDef("build", step_build, depends_on=("locate_sources",))),
        description="Loads Hetionet's 47,000 nodes and 2.25 million edges and the CL, UBERON and GO hierarchies into a checksummed SQLite graph.",
    ))
