"""Example: train the AGE-X age-stage classifier on SYNTHETIC data and evaluate it donor by donor.

The synthetic data has a planted age signal, so the classifier should beat the majority baseline;
on real data that is the question, not the assumption.

    python modules/domain_02_age_x/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_workflows.sandbox import Sandbox
    from modules.domain_01_biological_data.synthetic import write_h5ad

    with Sandbox() as box:
        version = box.register("synthetic_liver_example", write_h5ad(box.data / "synthetic-liver.h5ad"))
        train = box.run("aging.train_stage_classifier", {"dataset_version_id": version}, {"max_features": 10, "model_version": "example"})
        report = box.result(train["id"], "training-report.json")
        pseudo = box.run("aging.pseudobulk_evaluation", {"dataset_version_id": version}, {"max_features": 10})
        pb = box.result(pseudo["id"], "pseudobulk-report.json")
    d, b = report["donor_level_metrics"], report["baseline"]
    print(f"Held-out donors {report['heldout_donors']}: accuracy {d['accuracy']:.2f} against majority baseline {b['accuracy']:.2f}")
    print(f"Pseudobulk leave-one-donor-out ({pb['cell_type']}): accuracy {pb['metrics']['accuracy']:.2f} over {pb['metrics']['n']} donors")
    return {"training": report, "pseudobulk": pb}


if __name__ == "__main__":
    main()
