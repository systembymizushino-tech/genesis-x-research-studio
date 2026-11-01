"""Example: build the genome reference index from MINIATURE synthetic reference files, then test AGE-X's stable genes for enrichment.

    python modules/domain_03_omni_genome_x/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_workflows.sandbox import Sandbox
    from modules.domain_01_biological_data.synthetic import write_h5ad
    from modules.domain_03_omni_genome_x.fixtures import DATASET_NAMES, write_reference

    with Sandbox() as box:
        for key, path in write_reference(box.data).items():
            box.register(DATASET_NAMES[key], path)
        index = box.run("genomics.build_reference_index")
        version = box.register("synthetic_liver_example", write_h5ad(box.data / "synthetic-liver.h5ad"))
        box.run("aging.gene_stability_audit", {"dataset_version_id": version}, {"max_features": 6})
        run = box.run("genomics.enrichment")
        report = box.result(run["id"], "enrichment.json")
    print(f"Reference index: {index['outputs']['final']['counts']['gencode_mouse']} mouse genes")
    print(f"AGE-X genes selected in every fold: {', '.join(report['hits'])}")
    for collection in report["collections"]:
        top = collection["results"][0] if collection["results"] else None
        if top:
            print(f"  {collection['collection']}: {top['name']} ({top['overlap']} of {top['set_size']} genes, q = {top['q_value']:.3g})")
    return report


if __name__ == "__main__":
    main()
