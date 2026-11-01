"""Example: build a reference knowledge graph from MINIATURE synthetic sources in Hetionet format, then find a path.

    python modules/domain_11_knowledge_graph/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_workflows.sandbox import Sandbox
    from modules.domain_11_knowledge_graph.fixtures import DATASET_NAMES, write_sources
    from modules.domain_11_knowledge_graph.workflows import open_graph

    with Sandbox() as box:
        for key, path in write_sources(box.data / "kg").items():
            box.register(DATASET_NAMES[key], path)
        run = box.run("knowledge.build_reference_graph")
        with box.factory() as session:
            graph, _ = open_graph(session)
            paths = graph.paths("Gene::1029", "Disease::DOID:1612")
    counts = run["outputs"]["final"]["counts"]
    print(f"Graph: {counts['hetionet_nodes']} nodes, {counts['hetionet_edges']} edges")
    for path in paths:
        print("  " + path[0]["from"]["name"] + "".join(f" -[{step['verb']}]- {step['to']['name']}" for step in path))
    return {"counts": counts, "paths": paths}


if __name__ == "__main__":
    main()
