"""Example: rank candidate experiments by expected information per unit cost, on SYNTHETIC data.

    python modules/domain_08_experimental_science/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_workflows.sandbox import Sandbox
    from modules.domain_01_biological_data.synthetic import write_h5ad
    from modules.domain_08_experimental_science import value

    with Sandbox() as box:
        version = box.register("synthetic_liver_example", write_h5ad(box.data / "synthetic-liver.h5ad"))
        box.run("aging.gene_stability_audit", {"dataset_version_id": version}, {"max_features": 6})
        run = box.run("experiments.value_ranking", {"dataset_version_id": version},
                      {"young_label": "3 month-old stage", "old_label": "24 month-old stage", "top_genes": 4})
        report = box.result(run["id"], "experiment-value.json")
    for c in report["candidates"]:
        print(f"  #{c['rank']} {c['title']}: {c['animals_per_group']} per group, power {c['power']:.0%}, "
              f"{c['expected_bits']:.3f} bits for {c['cost']:.0f} units")
    ev = value.evaluate(prior=0.5, power=value.power_two_sample(0.8, 26), alpha=0.05, cost=400, weeks=4)
    print(f"Any design: d = 0.8 with 26 per group has power {ev['power']:.0%} and is worth {ev['expected_bits']:.3f} bits")
    return report


if __name__ == "__main__":
    main()
