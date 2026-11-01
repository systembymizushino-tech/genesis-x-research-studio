"""Example: record a result, run the reproducibility audit, change the result file, audit again.

    python modules/domain_19_scientific_integrity/examples/example_workflow.py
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
        qc = box.run("data.dataset_qc", {"dataset_version_id": version})
        first = box.result(box.run("integrity.reproducibility_audit")["id"], "integrity-audit.json")
        print(f"Before any change: {first['verdict']} ({sum(sum(c.values()) for c in first['counts'].values())} items checked, audit chain valid: {first['audit_chain']['valid']})")
        report = box.root / "results" / qc["id"] / "qc-report.json"
        report.write_text(report.read_text(encoding="utf-8") + "\n", encoding="utf-8")  # an edit after the fact
        second = box.result(box.run("integrity.reproducibility_audit")["id"], "integrity-audit.json")
        print(f"After editing one result file: {second['verdict']}")
        for item in second["changed"]:
            print(f"  changed: {item['kind']} {item['id']}: {item['detail']}")
    return second


if __name__ == "__main__":
    main()
